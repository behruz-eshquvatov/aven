import asyncio

from app.modules.writing.application.dtos import (
    EvaluationRequestDTO,
    EvaluationResponseDTO,
)
from app.modules.writing.application.interfaces import IAIEvaluationProvider
from app.modules.writing.domain.entities import (
    CriteriaFeedback,
    CriteriaScores,
    DetectionItem,
    DiagnosisDetail,
    WritingTaskType,
)
from app.modules.writing.domain.exceptions import EvaluatorProviderException


class MockWritingEvaluator(IAIEvaluationProvider):
    """
    Deterministic mock evaluator implementing IAIEvaluationProvider.

    Produces realistic, repeatable scoring and feedback for testing
    the entire lifecycle without external AI dependencies or API costs.
    """

    def __init__(
        self,
        simulated_delay: float = 0.0,
        force_failure: bool = False,
        force_malformed_scores: bool = False,
    ):
        self.simulated_delay = simulated_delay
        self.force_failure = force_failure
        self.force_malformed_scores = force_malformed_scores

    def get_provider_name(self) -> str:
        return "mock_evaluator"

    async def evaluate(self, request: EvaluationRequestDTO) -> EvaluationResponseDTO:
        if self.simulated_delay > 0:
            await asyncio.sleep(self.simulated_delay)

        if self.force_failure:
            raise EvaluatorProviderException("Simulated mock evaluation failure (test trigger).")

        words = request.word_count
        is_task1 = request.task_type in (WritingTaskType.TASK_1, WritingTaskType.TASK_1_GT)

        # Produce deterministic scores based on essay length and basic heuristics
        if self.force_malformed_scores:
            # Deliberately out-of-range band to test backend validation rules
            c1_score = 12.5
            c2_score = 6.0
            c3_score = 6.0
            c4_score = 6.0
        elif is_task1:
            if words < 100:
                c1_score, c2_score, c3_score, c4_score = 4.5, 5.0, 5.0, 4.5
            elif words < 140:
                c1_score, c2_score, c3_score, c4_score = 5.5, 6.0, 5.5, 5.5
            elif words < 180:
                c1_score, c2_score, c3_score, c4_score = 6.5, 6.5, 6.0, 6.0
            else:
                c1_score, c2_score, c3_score, c4_score = 7.0, 7.0, 6.5, 6.5
        else:  # Task 2
            if words < 150:
                c1_score, c2_score, c3_score, c4_score = 4.5, 5.0, 4.5, 4.5
            elif words < 220:
                c1_score, c2_score, c3_score, c4_score = 5.5, 5.5, 5.5, 5.5
            elif words < 280:
                c1_score, c2_score, c3_score, c4_score = 6.5, 6.5, 6.5, 6.0
            else:
                c1_score, c2_score, c3_score, c4_score = 7.0, 7.0, 7.0, 6.5

        if is_task1:
            criteria_scores = CriteriaScores.model_validate(
                {
                    "task_achievement": c1_score,
                    "task_response": None,
                    "coherence_cohesion": c2_score,
                    "lexical_resource": c3_score,
                    "grammatical_range_accuracy": c4_score,
                }
            )
            criteria_feedback = CriteriaFeedback.model_validate(
                {
                    "task_achievement": (
                        "The response selects and reports key visual features with adequate data accuracy. "
                        "An overview is present, though some minor comparative groupings could be sharper."
                        if words >= 150
                        else "The response is underlength (<150 words) and omits several significant trends."
                    ),
                    "coherence_cohesion": "Logical progression from introductory paraphrase to specific body paragraphs.",
                    "lexical_resource": "Adequate range of trend-describing vocabulary with few spelling inaccuracies.",
                    "grammatical_range_accuracy": "Mix of simple and complex structures; occasional comma-splice errors.",
                }
            )
            summary = f"Competent Task 1 report comprising {words} words. Key trends and comparative values are communicated."
            strengths = [
                "Clear overall trend highlighted",
                "Accurate reporting of extreme numerical points",
            ]
            weaknesses = [
                "Repetitive transitional words at paragraph beginnings",
                "Minor tense shifts when reporting historical figures",
            ]
            suggestions = [
                "Group similar data categories to produce more insightful comparisons.",
                "Ensure word count remains comfortably above 150 words.",
            ]
        else:
            criteria_scores = CriteriaScores.model_validate(
                {
                    "task_achievement": None,
                    "task_response": c1_score,
                    "coherence_cohesion": c2_score,
                    "lexical_resource": c3_score,
                    "grammatical_range_accuracy": c4_score,
                }
            )
            criteria_feedback = CriteriaFeedback.model_validate(
                {
                    "task_response": (
                        "The essay directly addresses all parts of the prompt with a clear position throughout."
                        if words >= 250
                        else "The response is underlength (<250 words) and arguments lack sufficient extension."
                    ),
                    "coherence_cohesion": "Well-sequenced paragraphs with clear topic sentences and appropriate linking words.",
                    "lexical_resource": "A wide range of topic-specific vocabulary used with good precision and collocations.",
                    "grammatical_range_accuracy": "Good variety of complex sentence structures with frequent error-free sentences.",
                }
            )
            summary = f"Well-structured argumentative essay of {words} words addressing the prompt topic with solid arguments."
            strengths = [
                "Clear thesis statement presented in the introduction",
                "Strong topic sentences guiding each body paragraph",
            ]
            weaknesses = [
                "Counter-argument in body paragraph 2 could be addressed more robustly",
                "Occasional over-generalization in conclusion",
            ]
            suggestions = [
                "Support assertions with specific illustrative examples or case evidence.",
                "Maintain formal academic register throughout all paragraphs.",
            ]

        detections = [
            DetectionItem.model_validate(
                {
                    "category": "grammar",
                    "label": "Article Usage",
                    "line": "Paragraph 2, Line 1",
                    "issue": "Missing definite article before specified noun",
                    "why_it_hurts_band": "Punctuation and article precision are evaluated under Grammatical Range & Accuracy.",
                    "fix": "Insert 'the' before noun phrase.",
                    "wrong_text": "in conclusion of graph",
                    "corrected_text": "in the conclusion of the graph",
                }
            ),
            DetectionItem.model_validate(
                {
                    "category": "lexical",
                    "label": "Academic Register",
                    "line": "Paragraph 3, Line 2",
                    "issue": "Informal vocabulary in formal academic essay",
                    "why_it_hurts_band": "Band 7+ Lexical Resource requires sustained formal register and collocation.",
                    "fix": "Use formal academic synonym.",
                    "wrong_text": "a lot of people think",
                    "corrected_text": "a significant proportion of individuals maintain",
                }
            ),
        ]

        diagnosis = DiagnosisDetail.model_validate(
            {
                "task_issues": []
                if words >= (150 if is_task1 else 250)
                else ["Underlength response"],
                "coherence_issues": ["Paragraph 2 transition could be more seamless"],
                "lexical_issues": ["Frequent repetition of prompt keywords"],
                "grammar_issues": ["Minor article and preposition omissions"],
            }
        )

        return EvaluationResponseDTO(
            model_name="ielts-eval-mock-v1",
            model_version="1.0.0",
            provider_name="mock_evaluator",
            criteria_scores=criteria_scores,
            criteria_feedback=criteria_feedback,
            summary=summary,
            strengths=strengths,
            weaknesses=weaknesses,
            suggestions=suggestions,
            diagnosis=diagnosis,
            detections=detections,
            raw_provider_payload={"is_mock": True, "input_word_count": words},
        )
