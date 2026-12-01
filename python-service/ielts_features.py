"""
ielts_features.py
=================
Turns an IELTS Task 2 essay (+ its question) into 21 numbers, grouped by the four IELTS criteria.
It is used by train_roberta_features.py, both for training and for scoring a new essay.

INSTALL (once):
    pip install spacy pyspellchecker scikit-learn pandas numpy
    python -m spacy download en_core_web_sm

THE 21 FEATURES (all are simple, transparent estimates, NOT an official IELTS marking tool)

 Task response
   essay_word_count        number of words
   paragraph_count         number of paragraphs (blank lines / line breaks separate paragraphs)
   main_idea_relevance     similarity (TF-IDF cosine) between the question and the essay, 0..1
   idea_development        share of body paragraphs that have >= 3 sentences AND an explanation/example marker
                           (because, for example, as a result, this means ...), 0..1
   position_consistency    1 = intro and conclusion both state a position and agree, 0.5 = only one states it,
                           0.25 = position phrases but no clear side, 0 = none or they contradict
 Coherence and cohesion
   linking_word_count      number of linking words/phrases (however, moreover, in addition, ...)
   sentences_per_paragraph average number of sentences per paragraph
   paragraph_length_balance 1 - (spread of paragraph lengths), 0..1 (0 if only one paragraph)
   linking_word_diversity  different linking expressions used / all linking expressions used, 0..1
   repeated_linking_words  how many times the most used linking expression appears
   logical_progression     0.5 * similarity of neighbouring paragraphs + 0.5 * share of paragraphs that start with a
                           transition ("Firstly,", "However,", "In conclusion,") , 0..1
 Lexical resource
   mtld                    vocabulary variety (Measure of Textual Lexical Diversity, higher = more varied)
   collocation_accuracy    share of adjective+noun, noun+noun and verb+noun pairs that are common in the
                           training essays (a pair is "common" if it appears in >= 5 other essays), 0..1
   vocabulary_appropriateness 1 - informal/vague words per 100 words / 10 (contractions, "kids", "a lot of", "stuff" ...)
   word_formation_errors   errors per 100 words: "informations", "childs", "more better", invented derivations
 Grammatical range and accuracy
   spelling_error_rate     misspelled (unknown) words per 100 words
   complex_sentence_share  share of sentences with a subordinate clause, 0..1
   sentence_structure_diversity  how evenly simple / compound / complex / compound-complex sentences are used, 0..1
   subordinate_clause_frequency  subordinate clauses per sentence
   punctuation_errors      punctuation errors per 100 words (missing space after comma, comma after "However"
                           missing, comma splice, lower-case "i", no capital letter ...)
   error_free_sentence_pct share (0..100) of sentences without spelling, word-formation, punctuation or simple
                           grammar errors (subject-verb agreement, a/an, "a problems", "many problem", repeated word)
"""
import html
import json
import math
import pickle
import re
import unicodedata
from collections import Counter

import numpy as np

FEATURE_NAMES = [
    # task response
    "essay_word_count", "paragraph_count", "main_idea_relevance", "idea_development", "position_consistency",
    # coherence and cohesion
    "linking_word_count", "sentences_per_paragraph", "paragraph_length_balance", "linking_word_diversity",
    "repeated_linking_words", "logical_progression",
    # lexical resource
    "mtld", "collocation_accuracy", "vocabulary_appropriateness", "word_formation_errors",
    # grammatical range and accuracy
    "spelling_error_rate", "complex_sentence_share", "sentence_structure_diversity",
    "subordinate_clause_frequency", "punctuation_errors", "error_free_sentence_pct",
]
FEATURE_GROUPS = {
    "Task response": FEATURE_NAMES[0:5],
    "Coherence and cohesion": FEATURE_NAMES[5:11],
    "Lexical resource": FEATURE_NAMES[11:15],
    "Grammatical range and accuracy": FEATURE_NAMES[15:21],
}
COUNT_LIKE = ["essay_word_count", "paragraph_count", "linking_word_count", "repeated_linking_words", "mtld"]  # log1p before scaling
INTEGER_FEATURES = ["essay_word_count", "paragraph_count", "linking_word_count", "repeated_linking_words"]   # whole numbers
DECIMALS = 2                # every feature value is rounded to 2 decimals (3.55, 0.67 ...), for training and for new essays

MIN_DOC_FREQ = 5            # a word pair is "common" if it is in at least this many other training essays

# ------------------------------------------------------------------------------ text preparation
_SPECIAL = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2026": "...",
            "\u00a0": " ", "\u2028": "\n", "\u2029": "\n", "\u200b": "", "\ufeff": "", "\u00ad": "", "\u02bc": "'"}


def prepare_paragraphs(raw):
    """Cleans an essay (HTML leftovers, odd characters, curly quotes) but KEEPS the paragraph structure.
    Returns a list of paragraph strings."""
    t = html.unescape(str(raw))
    for old, new in _SPECIAL.items():
        t = t.replace(old, new)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if ord(ch) < 128 and (ch >= " " or ch in "\n\r\t"))
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    paras = []
    for line in (re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n")):
        if not line:
            continue
        # a hard-wrapped line (the previous line has no end mark and this one starts in lower case) continues the paragraph
        if paras and not re.search(r"[.!?:\"')]$", paras[-1]) and line[0].islower():
            paras[-1] += " " + line
        else:
            paras.append(line)
    return paras


# ------------------------------------------------------------------------------ word lists
LINKERS = [
    "moreover", "furthermore", "in addition", "additionally", "besides", "what is more", "apart from this",
    "in the same way", "similarly", "likewise", "however", "nevertheless", "nonetheless", "on the other hand",
    "in contrast", "by contrast", "on the contrary", "conversely", "although", "even though", "whereas", "despite",
    "in spite of", "instead", "unlike", "therefore", "thus", "hence", "consequently", "as a result",
    "as a consequence", "for this reason", "because of this", "due to", "owing to", "accordingly", "firstly",
    "first of all", "secondly", "thirdly", "finally", "lastly", "to begin with", "in the first place",
    "subsequently", "afterwards", "meanwhile", "for example", "for instance", "such as", "namely",
    "in particular", "specifically", "to illustrate", "in conclusion", "to conclude", "in summary", "to sum up",
    "overall", "all in all", "in short", "in brief", "to summarize", "to summarise", "on the whole",
    "in other words", "that is to say", "above all", "indeed", "in fact", "as well as", "not only",
]
_LINK_ALT = "|".join(sorted((re.escape(x) for x in set(LINKERS)), key=len, reverse=True))
LINK_RE = re.compile(r"\b(" + _LINK_ALT + r")\b", re.I)
LINK_START_RE = re.compile(r"^(" + _LINK_ALT + r")\b", re.I)

COMMA_AFTER = ["however", "moreover", "furthermore", "in addition", "additionally", "nevertheless", "nonetheless",
               "on the other hand", "in contrast", "by contrast", "consequently", "as a result", "for example",
               "for instance", "in conclusion", "to conclude", "in summary", "to sum up", "firstly", "secondly",
               "thirdly", "finally", "lastly", "overall", "in fact", "similarly", "besides", "to begin with",
               "first of all", "in other words", "all in all", "on the whole"]
COMMA_AFTER_RE = re.compile(r"^(" + "|".join(sorted((re.escape(x) for x in COMMA_AFTER), key=len, reverse=True))
                            + r")(?![\w'])\s*(,?)(\s*\S)?", re.I)

DEV_RE = re.compile(r"\b(because|for example|for instance|such as|as a result|therefore|this means|due to|"
                    r"which leads to|leads to|lead to|result in|results in|resulting in|so that|in fact|consequently|"
                    r"since|thus|hence|in order to|this is why|that is why|as a consequence)\b", re.I)

INFORMAL_RE = re.compile(r"\b(gonna|wanna|gotta|kids?|guys?|lots of|a lot of|stuff|things?|really|cool|okay|ok|yeah|"
                         r"nice|awesome|stupid|crazy|huge|tons of|basically|actually|anyway|sort of|kind of|etc|"
                         r"and so on|and stuff|\w+n't|\w+'re|\w+'ve|\w+'ll|\w+'d|\w+'m)\b", re.I)

WRONG_FORMS = {"informations", "advices", "knowledges", "furnitures", "equipments", "homeworks", "feedbacks",
               "luggages", "stuffs", "evidences", "traffics", "peoples", "childs", "mans", "womans", "womens",
               "foots", "tooths", "mouses", "datas", "informations", "fruits's", "healths", "moneys", "weathers",
               "scenerys", "behaviours", "furnitures"}
WRONG_FORMS.discard("behaviours")            # valid plural in British English
DOUBLE_COMPARATIVE_RE = re.compile(
    r"\b(more|most)\s+(better|easier|cheaper|bigger|larger|smaller|higher|lower|faster|harder|worse|biggest|largest|"
    r"easiest|best|worst|highest|lowest|happier|happiest|healthier|healthiest)\b", re.I)
_SUFFIXES = ("ly", "ness", "ment", "ful", "less", "tion", "sion", "able", "ible", "ing", "ed", "er", "est", "ity",
             "ive", "ous", "al", "ic", "ize", "ise", "ation", "ers", "s")

SUB_DEPS = {"advcl", "ccomp", "relcl", "csubj", "csubjpass"}
POSITION_PHRASE_RE = re.compile(r"\b(in my opinion|in my view|i believe|i think|i would argue|i agree|i disagree|"
                                r"i strongly|this essay will|i am of the opinion|from my perspective|personally|"
                                r"i totally|i completely|i partly|i firmly)\b", re.I)
AGREE_RE = re.compile(r"(?<!dis)(?<!dis-)\b(agree|support|in favou?r|advocate|beneficial|benefits? outweigh|"
                      r"advantages? outweigh|positive)\b", re.I)
DISAGREE_RE = re.compile(r"\b(dis-?agree|oppose|against|do not agree|don't agree|do not think|don't think|"
                         r"disadvantages? outweigh|drawbacks? outweigh|negative)\b", re.I)

_STOP = set("""the a an and or but of to in on at for with by from as is are was were be been being it its this that these
those i you he she we they my your his her our their there here have has had do does did not no so if then than also can
could will would should may might must very more most such which who whom what when where why how about into over under
between among while because however some people think believe say many others other opinion agree disagree discuss view
views extent whether important positive negative development give reasons include examples own knowledge experience
writing least words essay write""".split())


def stem_analyzer(text):
    """content words cut to 5 letters (so 'advertising' and 'advertisements' match). Used for TF-IDF."""
    return [w[:5] for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3 and w not in _STOP]


# ------------------------------------------------------------------------------ spell checking (cached)
_SPELL = None
_SPELL_CACHE = {}


def is_unknown_word(w):
    global _SPELL
    r = _SPELL_CACHE.get(w)
    if r is None:
        if _SPELL is None:
            from spellchecker import SpellChecker
            _SPELL = SpellChecker(language="en")
        r = bool(_SPELL.unknown([w]))
        _SPELL_CACHE[w] = r
    return r


def is_known_word(w):
    return not is_unknown_word(w)


def word_formation_problem(w):
    """True for plural/derivation mistakes such as 'informations', 'childs' or a made-up derivation like 'unusefully'"""
    if w in WRONG_FORMS:
        return True
    if len(w) >= 6 and is_unknown_word(w):
        for suf in _SUFFIXES:
            if w.endswith(suf) and len(w) - len(suf) >= 3 and is_known_word(w[:-len(suf)]):
                return True                      # an unknown word built from a real word + an ending
    return False


# ------------------------------------------------------------------------------ MTLD
def _mtld_pass(tokens, threshold=0.72):
    factors, types, count = 0.0, set(), 0
    for tok in tokens:
        count += 1
        types.add(tok)
        if len(types) / count <= threshold:
            factors += 1
            types, count = set(), 0
    if count > 0:
        factors += (1 - len(types) / count) / (1 - threshold)
    return len(tokens) / factors if factors > 0 else float(len(tokens))


def mtld(tokens):
    if len(tokens) < 10:
        return float(len(set(tokens)))
    return (_mtld_pass(tokens) + _mtld_pass(tokens[::-1])) / 2


# ------------------------------------------------------------------------------ the extractor
class FeatureExtractor:
    def __init__(self):
        self.nlp = None
        self.tfidf = None            # scikit-learn vectorizer: only used while TRAINING (fit); not needed for scoring
        self.vocab = None            # portable copy of the TF-IDF vocabulary  {term: index}
        self.idf = None              # portable copy of the TF-IDF idf values  [float, ...]
        self.colloc_df = {}

    # ---- spaCy
    def load_nlp(self):
        if self.nlp is None:
            import spacy
            try:
                self.nlp = spacy.load("en_core_web_sm", disable=["ner"])
            except OSError:
                raise SystemExit("spaCy model missing. Run:  python -m spacy download en_core_web_sm")
        return self.nlp

    # ---- STAGE 1: everything that does not need training data
    def analyze(self, essays, n_process=1, batch_size=64, progress=True):
        nlp = self.load_nlp()
        paras_per_essay = [prepare_paragraphs(e) for e in essays]
        flat = [(i, p) for i, ps in enumerate(paras_per_essay) for p in ps]
        raws = [self._new_raw(ps) for ps in paras_per_essay]
        docs = nlp.pipe([p for _, p in flat], batch_size=batch_size, n_process=n_process)
        for k, ((i, par), doc) in enumerate(zip(flat, docs)):
            self._analyze_paragraph(raws[i], par, doc)
            if progress and (k + 1) % 5000 == 0:
                print(f"  analysed {k + 1}/{len(flat)} paragraphs", flush=True)
        for r in raws:
            r["mtld"] = mtld(r.pop("lemmas"))          # the word list is not needed any more (keeps the cache small)
        return raws

    @staticmethod
    def _new_raw(paras):
        return {"paragraphs": paras, "para_words": [], "para_sents": [], "para_dev": [], "lemmas": [],
                "links": Counter(), "informal": 0, "wordform": 0, "spell_bad": 0, "spell_tokens": 0,
                "punct": 0, "types": Counter(), "sub_total": 0, "complex_sents": 0, "sents": 0,
                "error_free": 0, "pairs": set()}

    def _analyze_paragraph(self, raw, par, doc):
        n_words = len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", par))
        raw["para_words"].append(n_words)
        raw["links"].update(m.group(1).lower() for m in LINK_RE.finditer(par))
        raw["informal"] += len(INFORMAL_RE.findall(par))
        raw["wordform"] += len(DOUBLE_COMPARATIVE_RE.findall(par))
        sents = [s for s in doc.sents if sum(t.is_alpha for t in s) >= 3]
        raw["para_sents"].append(len(sents))
        raw["para_dev"].append(bool(DEV_RE.search(par)) and len(sents) >= 3)
        last_sentence_flag = None
        for t in doc:
            if t.is_alpha:
                raw["lemmas"].append(t.lemma_.lower())
        for s in sents:
            flags = self._analyze_sentence(raw, s, doc)
            raw["sents"] += 1
            if not flags:
                raw["error_free"] += 1
            last_sentence_flag = flags
        # a paragraph that does not end with . ! ? " ' )
        if par and par[-1] not in ".!?\"')":
            raw["punct"] += 1
            if sents and last_sentence_flag is not None and not last_sentence_flag and sents:
                raw["error_free"] -= 1               # that last sentence is not error free after all
        # word pairs (adjective+noun, noun+noun, verb+noun)
        for t in doc:
            if not (t.is_alpha and t.head.is_alpha):
                continue
            if t.dep_ in ("amod", "compound") and t.head.pos_ == "NOUN" and t.pos_ in ("ADJ", "NOUN"):
                raw["pairs"].add(f"{t.lemma_.lower()}|{t.head.lemma_.lower()}")
            elif t.dep_ in ("dobj", "obj") and t.head.pos_ == "VERB" and t.pos_ == "NOUN":
                raw["pairs"].add(f"{t.head.lemma_.lower()}|{t.lemma_.lower()}")

    def _analyze_sentence(self, raw, s, doc):
        """returns the list of problems found in this sentence (empty = error free)"""
        problems = []
        text = s.text.strip()

        # --- sentence type (simple / compound / complex / compound-complex)
        sub = sum(1 for t in s if t.dep_ in SUB_DEPS)
        comp = any(t.dep_ == "conj" and t.pos_ in ("VERB", "AUX") and t.head.pos_ in ("VERB", "AUX") for t in s)
        raw["sub_total"] += sub
        raw["complex_sents"] += 1 if sub > 0 else 0
        raw["types"][(1 if comp else 0) + (2 if sub > 0 else 0)] += 1       # 0 simple, 1 compound, 2 complex, 3 both

        # --- spelling and word formation
        for t in s:
            if not t.is_alpha or len(t.text) < 3:
                continue
            raw["spell_tokens"] += 1
            w = t.text.lower()
            if (t.text[0].isupper() and not t.is_sent_start) or t.text.isupper():
                continue                                                      # names and acronyms
            if is_unknown_word(w):
                raw["spell_bad"] += 1
                problems.append("spelling")
            if word_formation_problem(w):
                raw["wordform"] += 1
                problems.append("wordform")

        # --- punctuation
        n_p = 0
        n_p += len(re.findall(r"[a-z][.!?]+[A-Z][a-z]|[a-z][,;:][A-Za-z]", text))        # missing space after . , ; :
        n_p += len(re.findall(r"\s[,;:!?]|\s\.(?!\.)", text))                              # space before , ; : ! ? .
        n_p += len(re.findall(r",,|;;|!!|\?\?|\.\.(?!\.)|,\.|\.,", text))                 # doubled marks
        n_p += len(re.findall(r"(?<![A-Za-z.'\-])i(?![A-Za-z.'\-])", text))                # lower-case "i"
        first_alpha = next((c for c in text if c.isalpha()), "")
        if first_alpha and first_alpha.islower():
            n_p += 1                                                                         # no capital letter
        m = COMMA_AFTER_RE.match(text)
        if m and m.group(2) == "" and m.group(3):
            n_p += 1                                                                         # "However the ..." (no comma)
        for t in s:                                                                          # comma splice
            if t.dep_ == "conj" and t.pos_ in ("VERB", "AUX") and t.head.pos_ in ("VERB", "AUX"):
                subj = [c for c in t.children if c.dep_ in ("nsubj", "nsubjpass")]
                if subj:
                    left = subj[0].left_edge.i
                    has_cc = any(c.dep_ == "cc" and t.head.i < c.i < t.i for c in t.head.children) or \
                        any(c.dep_ == "cc" and c.i < t.i and c.i >= left - 1 for c in t.children)
                    if left - 1 >= 0 and doc[left - 1].text == "," and not has_cc \
                            and doc[left].dep_ not in ("mark", "cc"):
                        n_p += 1
        if n_p:
            raw["punct"] += n_p
            problems.append("punct")

        # --- simple grammar rules
        g = 0
        for t in s:
            h = t.head
            if t.dep_ == "nsubj" and h.pos_ in ("VERB", "AUX") and not any(c.dep_ in ("conj", "cc") for c in t.children):
                plural = t.tag_ in ("NNS", "NNPS") or t.lower_ in ("they", "we")
                sing3 = t.tag_ in ("NN", "NNP") or t.lower_ in ("he", "she", "it")
                if (plural and h.tag_ == "VBZ") or (sing3 and h.tag_ == "VBP"):
                    g += 1                                                                    # people is / he have
            if t.tag_ == "VBZ" and any(c.tag_ == "MD" or (c.lower_ == "to" and c.dep_ == "aux") for c in t.children):
                g += 1                                                                        # can helps / to helps
            if t.lower_ in ("a", "an") and t.i + 1 < len(doc):
                nxt = doc[t.i + 1]
                if nxt.is_alpha and not nxt.text.isupper():
                    nl = nxt.lower_
                    if t.lower_ == "a" and nl[0] in "aeiou" and not nl.startswith(("uni", "use", "usu", "eur", "one", "once", "util", "ubi")):
                        g += 1                                                                # a apple
                    if t.lower_ == "an" and nl[0] not in "aeiou" and not nl.startswith(("hour", "honest", "honor", "honour", "heir")):
                        g += 1                                                                # an book
                if t.dep_ == "det" and h.tag_ == "NNS":
                    g += 1                                                                    # a problems
            if t.dep_ == "det" and ((t.lower_ in ("this", "that") and h.tag_ == "NNS") or
                                    (t.lower_ in ("these", "those") and h.tag_ == "NN")):
                g += 1                                                                        # this problems / these problem
            if t.lower_ == "many" and t.dep_ in ("amod", "det") and h.tag_ == "NN":
                g += 1                                                                        # many problem
            if t.lower_ == "much" and t.dep_ in ("amod", "det") and h.tag_ == "NNS":
                g += 1                                                                        # much problems
        if re.search(r"\b(?!that\b|had\b)(\w+)\s+\1\b", text.lower()):
            g += 1                                                                            # the the
        if g:
            problems.append("grammar")
        return problems

    # ---- STAGE 2: features that need training data (TF-IDF vocabulary, common word pairs)
    def fit(self, raws, prompts, train_idx):
        from sklearn.feature_extraction.text import TfidfVectorizer
        texts = [" ".join(raws[i]["paragraphs"]) for i in train_idx] + [prompts[i] for i in train_idx]
        self.tfidf = TfidfVectorizer(analyzer=stem_analyzer, sublinear_tf=True, min_df=3).fit(texts)
        self._from_sklearn(self.tfidf)
        df = Counter()
        for i in train_idx:
            df.update(raws[i]["pairs"])
        self.colloc_df = {p: c for p, c in df.items() if c >= MIN_DOC_FREQ}
        print(f"fitted: {len(self.tfidf.vocabulary_)} TF-IDF terms, {len(self.colloc_df)} common word pairs")

    def _from_sklearn(self, tfidf):
        self.vocab = {str(k): int(v) for k, v in tfidf.vocabulary_.items()}
        self.idf = [float(x) for x in tfidf.idf_]

    def _vector(self, text):
        """TF-IDF vector as {term_index: weight}, L2-normalised. Same maths as scikit-learn's TfidfVectorizer with
        sublinear_tf=True (weight = (1 + ln count) * idf), but with no scikit-learn needed."""
        counts = Counter(t for t in stem_analyzer(text) if t in self.vocab)
        vec = {self.vocab[t]: (1.0 + math.log(c)) * self.idf[self.vocab[t]] for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        return {i: v / norm for i, v in vec.items()} if norm > 0 else vec

    @staticmethod
    def _dot(a, b):
        if len(a) > len(b):
            a, b = b, a
        return float(sum(v * b.get(i, 0.0) for i, v in a.items()))

    def features(self, raws, prompts, train_mask=None):
        """returns a (n_essays, 21) float array in the order of FEATURE_NAMES, every value rounded to 2 decimals"""
        n = len(raws)
        train_mask = np.zeros(n, dtype=bool) if train_mask is None else np.asarray(train_mask, dtype=bool)
        out = np.zeros((n, len(FEATURE_NAMES)), dtype=np.float64)
        for i, r in enumerate(raws):
            prompt_vec = self._vector(prompts[i])
            essay_vec = self._vector(" ".join(r["paragraphs"]))
            para_vecs = [self._vector(p) for p in r["paragraphs"]]
            out[i] = self._essay_features(r, prompt_vec, essay_vec, para_vecs, bool(train_mask[i]))
        return np.round(out, DECIMALS)                  # the model always sees the same rounded numbers as the feature table

    def _essay_features(self, r, prompt_vec, essay_vec, para_vecs, is_train):
        paras = r["paragraphs"]
        k = max(len(paras), 1)
        n_words = max(sum(r["para_words"]), 1)
        n_sents = max(r["sents"], 1)
        f = {}
        # --- task response
        f["essay_word_count"] = sum(r["para_words"])
        f["paragraph_count"] = len(paras)
        f["main_idea_relevance"] = self._dot(prompt_vec, essay_vec)
        body_idx = list(range(1, len(paras) - 1)) if len(paras) >= 3 else list(range(len(paras)))
        f["idea_development"] = float(np.mean([r["para_dev"][j] for j in body_idx])) if body_idx else 0.0
        f["position_consistency"] = self._position(paras)
        # --- coherence and cohesion
        links = r["links"]
        total_links = sum(links.values())
        f["linking_word_count"] = total_links
        f["sentences_per_paragraph"] = r["sents"] / k
        pw = np.array(r["para_words"], dtype=float)
        f["paragraph_length_balance"] = 0.0 if len(pw) < 2 or pw.mean() == 0 else float(np.clip(1 - pw.std() / pw.mean(), 0, 1))
        f["linking_word_diversity"] = len(links) / total_links if total_links else 0.0
        f["repeated_linking_words"] = max(links.values()) if links else 0
        if len(paras) >= 2 and para_vecs:
            sims = [self._dot(para_vecs[j], para_vecs[j + 1]) for j in range(len(paras) - 1)]
            starts = [1.0 if LINK_START_RE.match(p) else 0.0 for p in paras[1:]]
            f["logical_progression"] = 0.5 * float(np.mean(sims)) + 0.5 * float(np.mean(starts))
        else:
            f["logical_progression"] = 0.0
        # --- lexical resource
        f["mtld"] = r["mtld"]
        if r["pairs"]:
            if is_train:                                    # leave the essay itself out of its own reference counts
                ok = sum(1 for p in r["pairs"] if self.colloc_df.get(p, 0) - 1 >= MIN_DOC_FREQ)
            else:
                ok = sum(1 for p in r["pairs"] if self.colloc_df.get(p, 0) >= MIN_DOC_FREQ)
            f["collocation_accuracy"] = ok / len(r["pairs"])
        else:
            f["collocation_accuracy"] = 0.0
        f["vocabulary_appropriateness"] = 1.0 - min(1.0, (100.0 * r["informal"] / n_words) / 10.0)
        f["word_formation_errors"] = 100.0 * r["wordform"] / n_words
        # --- grammatical range and accuracy
        f["spelling_error_rate"] = 100.0 * r["spell_bad"] / max(r["spell_tokens"], 1)      # misspelled words per 100 words
        f["complex_sentence_share"] = r["complex_sents"] / n_sents
        counts = np.array([r["types"].get(t, 0) for t in range(4)], dtype=float)
        if counts.sum() > 0:
            p = counts[counts > 0] / counts.sum()
            f["sentence_structure_diversity"] = float(-(p * np.log(p)).sum() / math.log(4))
        else:
            f["sentence_structure_diversity"] = 0.0
        f["subordinate_clause_frequency"] = r["sub_total"] / n_sents
        f["punctuation_errors"] = 100.0 * r["punct"] / n_words
        f["error_free_sentence_pct"] = 100.0 * max(r["error_free"], 0) / n_sents
        return [f[name] for name in FEATURE_NAMES]

    @staticmethod
    def _position(paras):
        if not paras:
            return 0.0
        if len(paras) >= 2:
            intro, concl = paras[0], paras[-1]
        else:
            sents = re.split(r"(?<=[.!?])\s+", paras[0])
            intro, concl = sents[0], sents[-1]

        def stance(t):
            a, d = len(AGREE_RE.findall(t)), len(DISAGREE_RE.findall(t))
            return int(np.sign(a - d))
        s1, s2 = stance(intro), stance(concl)
        if s1 != 0 and s2 != 0:
            return 1.0 if s1 == s2 else 0.0
        if s1 != 0 or s2 != 0:
            return 0.5
        return 0.25 if POSITION_PHRASE_RE.search(intro) or POSITION_PHRASE_RE.search(concl) else 0.0

    # ---- convenience for ONE new essay
    def extract(self, essay, question):
        raws = self.analyze([essay], progress=False)
        return self.features(raws, [question])[0]

    # ---- save / load the fitted parts
    def save(self, path):
        """Writes the learned parts as plain JSON (no pickle, so it does not depend on library versions)."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"format": "portable-v1", "vocab": self.vocab, "idf": self.idf, "colloc_df": self.colloc_df}, f)

    @classmethod
    def load(cls, path):
        """Loads feature_resources.json (new) or the older feature_resources.pkl (needs scikit-learn installed)."""
        ex = cls()
        if str(path).endswith(".json"):
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            ex.vocab, ex.idf, ex.colloc_df = d["vocab"], d["idf"], d["colloc_df"]
        else:
            with open(path, "rb") as f:
                d = pickle.load(f)
            ex.tfidf, ex.colloc_df = d["tfidf"], d["colloc_df"]
            ex._from_sklearn(ex.tfidf)
        return ex
