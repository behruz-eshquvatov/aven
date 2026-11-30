# Module Contracts & Interface Specifications

This reference specifies the public interface contracts, Data Transfer Objects (DTOs), and domain events for inter-module communication in the IELTS platform.

---

## 1. Identity & Access Module (`identity_access`)

### Public Contract:
```python
from abc import ABC, abstractmethod
from typing import Optional
from pydantic import BaseModel

class UserDTO(BaseModel):
    id: str
    email: str
    full_name: str
    role: str  # student, teacher, organization_admin, platform_admin
    organization_id: Optional[str] = None
    is_active: bool

class IIdentityAccessContract(ABC):
    @abstractmethod
    async def get_user_by_id(self, user_id: str) -> Optional[UserDTO]:
        """Fetch user by unique ID."""
        ...

    @abstractmethod
    async def verify_tenant_access(self, user_id: str, organization_id: str) -> bool:
        """Verify whether user belongs to the specified organization."""
        ...
```

---

## 2. Examination Module (`examination`)

### Public Contract:
```python
from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

class AttemptSummaryDTO(BaseModel):
    attempt_id: str
    student_id: str
    test_id: str
    section: str  # listening, reading, writing
    band_score: Optional[float]
    total_time_spent_seconds: int
    submitted_at: datetime
    risk_level: str  # clean, low, medium, high

class IExaminationContract(ABC):
    @abstractmethod
    async def get_attempt_summary(self, attempt_id: str) -> Optional[AttemptSummaryDTO]:
        """Fetch public summary of a completed test attempt."""
        ...

    @abstractmethod
    async def list_student_attempts(
        self, student_id: str, section: Optional[str] = None
    ) -> List[AttemptSummaryDTO]:
        """List all attempts for a given student across sections."""
        ...
```

### Published Domain Events:
- `ExamAttemptSubmittedEvent`:
  ```python
  class ExamAttemptSubmittedEvent(BaseModel):
      attempt_id: str
      student_id: str
      organization_id: Optional[str]
      section: str
      band_score: float
      time_spent_seconds: int
      submitted_at: datetime
      risk_points: int
  ```

---

## 3. Classroom & Homework Module (`classroom`)

### Public Contract:
```python
from abc import ABC, abstractmethod
from typing import List
from pydantic import BaseModel

class ClassMemberDTO(BaseModel):
    student_id: str
    full_name: str
    email: str
    enrolled_at: str

class IClassroomContract(ABC):
    @abstractmethod
    async def list_class_students(self, class_id: str, teacher_id: str) -> List[ClassMemberDTO]:
        """List students enrolled in a teacher's class."""
        ...

    @abstractmethod
    async def is_student_in_teacher_class(self, teacher_id: str, student_id: str) -> bool:
        """Verify if a student belongs to any class taught by the teacher."""
        ...
```

---

## 4. AI Writing Evaluation Module (`ai_evaluation`)

### Public Contract:
```python
from abc import ABC, abstractmethod
from typing import List, Dict
from pydantic import BaseModel

class WritingEvaluationCriteriaDTO(BaseModel):
    task_achievement_or_response: float
    coherence_and_cohesion: float
    lexical_resource: float
    grammatical_range_and_accuracy: float
    overall_band: float

class WritingEvaluationResultDTO(BaseModel):
    analysis_id: str
    attempt_id: str
    criteria: WritingEvaluationCriteriaDTO
    summary: str
    strengths: List[str]
    weaknesses: List[str]
    improvement_suggestions: List[str]
    off_topic_flag: bool
    ai_generated_risk_flag: bool

class IWritingEvaluationContract(ABC):
    @abstractmethod
    async def evaluate_essay(
        self, task_type: str, prompt: str, essay_text: str, duration_seconds: int
    ) -> WritingEvaluationResultDTO:
        """Trigger AI evaluation of a student essay via OpenRouter."""
        ...
```

---

## 5. Analytics & Diagnostics Module (`analytics`)

### Published Integration Handlers:
- Consumes `ExamAttemptSubmittedEvent`:
  - Updates student daily study heatmaps.
  - Updates weekly/monthly/lifetime band progression points.
  - Incrementally updates mistake frequency counters per question family.
