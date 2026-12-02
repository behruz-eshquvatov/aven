"""
scorer.py
=========
Scores one IELTS Task 2 essay with the trained RoBERTa + 21-features model.
INFERENCE ONLY: no training code, no internet needed.

It must work exactly like the training script (train_roberta_features.py), step by step:
    1. extract the 21 features of the essay           (ielts_features.py)
    2. scale them with the numbers saved in info.json  (log1p for count-like features, then z-score, clip +-5)
    3. tokenize question + essay for RoBERTa           (beginning + end of a long essay are kept)
    4. run the network, undo the target scaling, round to the nearest 0.5

Files needed in MODEL_DIR:
    best_model.pt              the trained weights
    info.json                  settings + feature scaling + target scaling
    tokenizer.json             the RoBERTa tokenizer
    feature_resources.json     TF-IDF vocabulary and common word pairs (made by export_resources.py)
"""
import json
import os
import threading
import time

import numpy as np
import torch
import torch.nn as nn
from tokenizers import Tokenizer
from transformers import RobertaConfig, RobertaModel

from ielts_features import COUNT_LIKE, FEATURE_NAMES, FeatureExtractor, prepare_paragraphs

# Aven's names for the four criteria, in the order the model predicts them (TA, CC, LR, GR)
CRITERIA_KEYS = ["taskResponse", "coherenceCohesion", "lexicalResource", "grammaticalRangeAccuracy"]


def round_half(x):
    return np.floor(np.asarray(x, dtype=float) * 2 + 0.5) / 2


def ielts_round(x):
    """IELTS rounding of an average: .25 -> .5, .75 -> next whole number"""
    x = float(x)
    f = np.floor(x)
    r = x - f
    return float(f + (0.0 if r < 0.25 else 0.5 if r < 0.75 else 1.0))


def roberta_base_config():
    """The settings of 'roberta-base', written out here so the service never has to download anything."""
    return RobertaConfig(
        vocab_size=50265, hidden_size=768, num_hidden_layers=12, num_attention_heads=12, intermediate_size=3072,
        hidden_act="gelu", hidden_dropout_prob=0.0, attention_probs_dropout_prob=0.0, max_position_embeddings=514,
        type_vocab_size=1, initializer_range=0.02, layer_norm_eps=1e-5, pad_token_id=1, bos_token_id=0, eos_token_id=2,
    )


class FusionRegressor(nn.Module):
    """The same network as in training. Layer names must stay identical, or the saved weights will not fit."""

    def __init__(self, config, n_features, n_targets=4, use_features=True):
        super().__init__()
        self.backbone = RobertaModel(config)
        self.use_features = use_features
        self.feature_net = nn.Sequential(nn.Linear(n_features, 64), nn.GELU(), nn.Dropout(0.1))
        fused = config.hidden_size + (64 if use_features else 0)
        self.shared = nn.Sequential(nn.Dropout(0.1), nn.Linear(fused, 256), nn.GELU(), nn.Dropout(0.1))
        self.head = nn.Linear(256, n_targets)

    def forward(self, input_ids, attention_mask, features):
        hidden = self.backbone(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state.float()
        mask = attention_mask.unsqueeze(-1).float()
        pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
        x = torch.cat([pooled, self.feature_net(features.float())], dim=1) if self.use_features else pooled
        return self.head(self.shared(x))


class EssayScorer:
    def __init__(self, model_dir, model_version=None):
        self.model_dir = model_dir
        with open(os.path.join(model_dir, "info.json"), encoding="utf-8") as f:
            self.info = json.load(f)
        if self.info.get("feature_names") != FEATURE_NAMES:
            raise RuntimeError("The feature list in info.json is different from ielts_features.py. "
                               "The model and the feature code must come from the same training run.")
        self.model_version = model_version or self.info.get("model_version") or os.path.basename(os.path.normpath(model_dir))

        # --- tokenizer (the tokenizers library only: it does not depend on the transformers version)
        self.tokenizer = Tokenizer.from_file(os.path.join(model_dir, "tokenizer.json"))
        self.cls_id = self.tokenizer.token_to_id("<s>")
        self.sep_id = self.tokenizer.token_to_id("</s>")
        self.pad_id = self.tokenizer.token_to_id("<pad>")
        if None in (self.cls_id, self.sep_id, self.pad_id):
            raise RuntimeError("tokenizer.json is not a RoBERTa tokenizer (<s>, </s>, <pad> not found).")
        self.max_length = int(self.info["max_length"])
        self.head_fraction = float(self.info.get("head_fraction", 0.7))
        self.prompt_max_tokens = int(self.info.get("prompt_max_tokens", 96))

        # --- network
        if self.info["model_name"] != "roberta-base":
            raise RuntimeError(f"This service only knows 'roberta-base', but the model was trained from {self.info['model_name']}.")
        self.model = FusionRegressor(roberta_base_config(), len(FEATURE_NAMES), use_features=self.info["use_features"])
        state = torch.load(
            os.path.join(model_dir, "best_model.pt"), map_location="cpu", weights_only=True
        )
        missing, unexpected = self.model.load_state_dict(state, strict=False)
        # "position_ids" is a buffer that some library versions save and others do not: harmless
        missing = [k for k in missing if not k.endswith("position_ids")]
        unexpected = [k for k in unexpected if not k.endswith("position_ids")]
        if missing or unexpected:
            raise RuntimeError(f"The saved weights do not fit the network. Missing: {missing[:5]} Unexpected: {unexpected[:5]}")
        self.model.eval()
        torch.set_num_threads(int(os.environ.get("TORCH_NUM_THREADS", os.cpu_count() or 1)))

        # --- features
        self.f_mean = np.array(self.info["feature_mean"], dtype=np.float64)
        self.f_std = np.array(self.info["feature_std"], dtype=np.float64)
        self.y_mean = np.array(self.info["y_mean"], dtype=np.float64)
        self.y_std = np.array(self.info["y_std"], dtype=np.float64)
        self.extractor = FeatureExtractor.load(os.path.join(model_dir, "feature_resources.json"))
        self.extractor.load_nlp()
        self._lock = threading.Lock()          # one essay at a time: the CPU is the limit

    # ---- helpers that mirror the training script
    def _scale_features(self, x):
        x = np.array(x, dtype=np.float64, copy=True)[None, :]
        idx = [FEATURE_NAMES.index(n) for n in COUNT_LIKE]
        x[:, idx] = np.log1p(np.clip(x[:, idx], 0, None))
        return np.clip((x - self.f_mean) / self.f_std, -5, 5).astype(np.float32)

    def _encode(self, question, essay_text):
        p = self.tokenizer.encode(question, add_special_tokens=False).ids[: self.prompt_max_tokens]
        e = self.tokenizer.encode(essay_text, add_special_tokens=False).ids
        room = self.max_length - 4 - len(p)                    # RoBERTa adds 4 special tokens for a pair
        cut = len(e) > room
        if cut:
            head = int(room * self.head_fraction)
            tail = room - head
            e = e[:head] + (e[-tail:] if tail > 0 else [])
        return [self.cls_id] + p + [self.sep_id, self.sep_id] + e + [self.sep_id], cut

    # ---- the one public method
    def score(self, essay, question):
        started = time.perf_counter()
        paragraphs = prepare_paragraphs(essay)
        if not paragraphs:
            raise ValueError("The essay has no readable text.")
        with self._lock:
            raws = self.extractor.analyze([essay], progress=False)
            feats = self.extractor.features(raws, [question])[0]
            ids, was_cut = self._encode(question, " ".join(paragraphs))
            input_ids = torch.tensor([ids])
            attention_mask = torch.ones_like(input_ids)
            features = torch.tensor(self._scale_features(feats))
            with torch.inference_mode():
                out = self.model(input_ids, attention_mask, features).float().numpy()[0]
        raw = np.clip(out * self.y_std + self.y_mean, 0, 9)
        bands = [float(b) for b in round_half(raw)]
        return {
            "modelVersion": self.model_version,
            "overallBand": ielts_round(np.mean(bands)),
            "criteriaScores": dict(zip(CRITERIA_KEYS, bands)),
            "rawScores": {k: round(float(v), 3) for k, v in zip(CRITERIA_KEYS, raw)},
            "features": {n: float(v) for n, v in zip(FEATURE_NAMES, feats)},
            "essayWasShortened": bool(was_cut),
            "latencyMs": int((time.perf_counter() - started) * 1000),
        }
