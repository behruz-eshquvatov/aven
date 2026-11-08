import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useLocation, useParams } from "react-router-dom";
import { ArrowDownRight, ArrowRight, ArrowUpRight, ChevronDown, Send, X, ExternalLink, CheckCircle2, XCircle, Clock, BookOpen, Smartphone, AlertTriangle, ShieldCheck } from "lucide-react";
import { PanelShell, SectionTitle } from "../../components/teacher/TeacherPanelPrimitives";
import { teacherStudents } from "../../data/teacherPanel";
import { useLanguage } from "../../context/LanguageContext";
import { teacherTranslations } from "../../data/teacherTranslations";
import { getTeacherStudentDirectoryAttempts, getTeacherStudentAttemptDetail, setStudentPhoneExemption } from "../../services/teacherService";

const performanceFilterOptions = ["Listening", "Reading", "Writing Task 1", "Writing Task 2"];
const blueCohortProfileScoreMap = {
  "amina-n": { score: 7.0, previousWeekScore: 6.5 },
  "diyor-r": { score: 5.5, previousWeekScore: 6.0 },
  "kamola-y": { score: 6.5, previousWeekScore: 6.0 },
  "behruz-t": { score: 7.5, previousWeekScore: 8.0 },
  "nilufar-m": { score: 7.0, previousWeekScore: 7.0 },
  "shahzod-u": { score: 6.0, previousWeekScore: 6.0 },
};

function getClassStudentIndex(student) {
  return teacherStudents
    .filter((item) => item.className === student.className)
    .findIndex((item) => item.id === student.id);
}

function snapBandScore(value) {
  return Math.round(value * 2) / 2;
}

function clampBandScore(value) {
  return Math.max(4.0, Math.min(9.0, snapBandScore(value)));
}

function getStudentScoreMetrics(student) {
  const routedScore = Number.isFinite(student.score) ? snapBandScore(student.score) : null;
  const routedPreviousWeekScore = Number.isFinite(student.previousWeekScore)
    ? snapBandScore(student.previousWeekScore)
    : null;

  if (routedScore !== null && routedPreviousWeekScore !== null) {
    const trendDelta = snapBandScore(routedScore - routedPreviousWeekScore);

    return {
      averageScore: routedScore,
      previousAverageScore: routedPreviousWeekScore,
      direction: trendDelta > 0 ? "up" : trendDelta < 0 ? "down" : "flat",
    };
  }

  const blueCohortScore = blueCohortProfileScoreMap[student.id];

  if (blueCohortScore) {
    const averageScore = snapBandScore(blueCohortScore.score);
    const previousAverageScore = snapBandScore(blueCohortScore.previousWeekScore);
    const trendDelta = snapBandScore(averageScore - previousAverageScore);

    return {
      averageScore,
      previousAverageScore,
      direction: trendDelta > 0 ? "up" : trendDelta < 0 ? "down" : "flat",
    };
  }

  const parsedAverageScore = Number.parseFloat(
    student.currentBand ?? student.band ?? student.score,
  );
  const averageScore = Number.isFinite(parsedAverageScore) ? snapBandScore(parsedAverageScore) : null;
  const classStudentIndex = Math.max(0, getClassStudentIndex(student));
  const seededPreviousWeekDelta = [0.5, -0.5, 0.5, -0.5, 0.0][classStudentIndex % 5];
  const previousAverageScore = averageScore !== null
    ? snapBandScore(averageScore - seededPreviousWeekDelta)
    : null;
  const trendDelta = averageScore !== null && previousAverageScore !== null
    ? snapBandScore(averageScore - previousAverageScore)
    : 0;

  return {
    averageScore,
    previousAverageScore,
    direction: trendDelta > 0 ? "up" : trendDelta < 0 ? "down" : "flat",
  };
}

function getStudentSeed(student) {
  return Array.from(student.id).reduce((total, char) => total + char.charCodeAt(0), 0);
}

function isListeningRelated(content) {
  return (
    content.includes("listening") ||
    content.includes("multiple choice") ||
    content.includes("map") ||
    content.includes("note") ||
    content.includes("distractor") ||
    content.includes("form")
  );
}

function isReadingRelated(content) {
  return (
    content.includes("reading") ||
    content.includes("inference") ||
    content.includes("headings") ||
    content.includes("detail") ||
    content.includes("true-false") ||
    content.includes("timing") ||
    content.includes("pacing")
  );
}

function isWritingTask1Related(content) {
  return (
    content.includes("task 1") ||
    content.includes("overview") ||
    content.includes("report") ||
    content.includes("graph") ||
    content.includes("chart")
  );
}

function isWritingTask2Related(content) {
  return (
    content.includes("task 2") ||
    content.includes("essay") ||
    content.includes("cohesion") ||
    content.includes("conclusion") ||
    content.includes("argument")
  );
}

function toTitleCase(value) {
  return value
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function buildStudentEmail(student) {
  if (student.email) {
    return student.email;
  }

  const baseName = String(student?.name || student?.id || "student");
  return `${baseName.toLowerCase().trim().replace(/\s+/g, ".").replace(/[^a-z.]/g, "")}@ieltsai.app`;
}

function getPerformanceTaskLabels(student) {
  const weakArea = (student.weakArea ?? "").toLowerCase();

  if (
    weakArea.includes("listening") ||
    weakArea.includes("map") ||
    weakArea.includes("note") ||
    weakArea.includes("form") ||
    weakArea.includes("sentence")
  ) {
    return ["Listening practice set", "Listening correction drill"];
  }

  if (
    weakArea.includes("reading") ||
    weakArea.includes("headings") ||
    weakArea.includes("detail") ||
    weakArea.includes("inference") ||
    weakArea.includes("true-false")
  ) {
    return ["Reading practice set", "Reading question drill"];
  }

  if (
    weakArea.includes("writing") ||
    weakArea.includes("essay") ||
    weakArea.includes("task") ||
    weakArea.includes("cohesion") ||
    weakArea.includes("coherence")
  ) {
    return ["Grammar accuracy drill", "Sentence structure set"];
  }

  return ["Skill practice set", "Progress check"];
}

function getRelativeSubmissionTime(student) {
  const match = student.lastSubmission?.match(/-\s*(.+)$/);
  return match?.[1] ?? "recently";
}

const aminaTestTypeProfiles = {
  Listening: {
    snapshotItems: [
      { label: "Weak Area", value: "Multiple Choice" },
      { label: "Accuracy", value: "52%" },
      { label: "Common Errors", value: "numbers, fast listening" },
      { label: "Last Review", value: "Listening section 2" },
    ],
    recommendations: [
      "AI suggests more listening work on distractor recognition before the final option is selected.",
      "The next priority is catching numbers and dates accurately when the audio speed increases.",
      "The student should delay answer commitment and listen through the full option set first.",
    ],
  },
  Reading: {
    snapshotItems: [
      { label: "Weak Area", value: "Inference Questions" },
      { label: "Accuracy", value: "61%" },
      { label: "Common Errors", value: "trap options, rushed scanning" },
      { label: "Last Review", value: "Passage 3 timed set" },
    ],
    recommendations: [
      "AI suggests targeted reading work on inference questions backed by exact line evidence.",
      "The student should improve pace control so accuracy stays stable in the final passage.",
      "The next focus is rejecting answer choices that sound logical but are not fully supported by the text.",
    ],
  },
  "Writing Task 1": {
    layout: "writing",
    topItems: [
      { label: "Average score", value: "6.0" },
      { label: "Weak areas", value: "Overview control, comparison language" },
    ],
    rubricItems: [
      { label: "Coherence and Cohesion", value: "6.0" },
      { label: "Lexical resource", value: "6.0" },
      { label: "Grammatical Range", value: "5.5" },
      { label: "Task Achievement", value: "6.5" },
    ],
    recommendations: [
      "AI suggests improving overview sentences so the main trends are clear before supporting details appear.",
      "The next priority is selecting and grouping key features instead of listing data mechanically.",
      "The student should practice comparison language to make score movement and contrast more precise.",
    ],
  },
  "Writing Task 2": {
    layout: "writing",
    topItems: [
      { label: "Average score", value: "6.5" },
      { label: "Weak areas", value: "Cohesion, idea support" },
    ],
    rubricItems: [
      { label: "Coherence and Cohesion", value: "6.0" },
      { label: "Lexical resource", value: "6.5" },
      { label: "Grammatical Range", value: "6.5" },
      { label: "Task Achievement", value: "7.0" },
    ],
    recommendations: [
      "AI suggests improving paragraph cohesion so each idea develops more clearly from claim to support.",
      "The next priority is deeper explanation after each main point instead of moving on too quickly.",
      "The student should review linking and referencing so transitions feel natural rather than repeated.",
    ],
  },
};

function buildWritingWeakAreas(selectedTestType, focusArea, seed) {
  const fallbackAreas = selectedTestType === "Writing Task 1"
    ? ["Overview control", "Key feature selection", "Comparison language", "Trend grouping"]
    : ["Cohesion", "Idea support", "Lexical resource", "Argument balance"];
  const normalizedFocusArea = toTitleCase(focusArea);
  const alternateArea = fallbackAreas.find((item) => item.toLowerCase() !== normalizedFocusArea.toLowerCase())
    ?? fallbackAreas[seed % fallbackAreas.length];

  return [normalizedFocusArea, alternateArea]
    .filter((item, index, array) => array.findIndex((entry) => entry.toLowerCase() === item.toLowerCase()) === index)
    .join(", ");
}

function buildWritingRubricItems(selectedTestType, averageBand, seed) {
  const safeAverageBand = Number.isFinite(averageBand) ? clampBandScore(averageBand) : 6.0;
  const offsets = selectedTestType === "Writing Task 1"
    ? [0, 0, -0.5, 0.5]
    : [-0.5, 0, 0, 0.5];
  const seedAdjustments = [-0.5, 0, 0.5];

  return [
    "Coherence and Cohesion",
    "Lexical resource",
    "Grammatical Range",
    "Task Achievement",
  ].map((label, index) => ({
    label,
    value: clampBandScore(
      safeAverageBand + offsets[index] + seedAdjustments[(seed + index) % seedAdjustments.length] * 0.5,
    ).toFixed(1),
  }));
}

function getDefaultTestType(student) {
  const content = `${student.weakArea ?? ""} ${student.notes ?? ""}`.toLowerCase();

  if (isListeningRelated(content)) {
    return "Listening";
  }

  if (isReadingRelated(content)) {
    return "Reading";
  }

  if (isWritingTask1Related(content)) {
    return "Writing Task 1";
  }

  if (isWritingTask2Related(content)) {
    return "Writing Task 2";
  }

  return "Listening";
}

function getStudentTestTypeProfile(student, selectedTestType) {
  if (student.id === "amina-n" && aminaTestTypeProfiles[selectedTestType]) {
    return aminaTestTypeProfiles[selectedTestType];
  }

  const seed = getStudentSeed(student);
  const weakArea = student.weakArea ?? "priority review";
  const weakAreaLower = weakArea.toLowerCase();
  const currentBand = Number.parseFloat(student.currentBand ?? student.band ?? student.score);
  const safeBand = Number.isFinite(currentBand) ? snapBandScore(currentBand) : null;

  if (selectedTestType === "Listening") {
    const focusArea = isListeningRelated(weakAreaLower)
      ? toTitleCase(weakArea)
      : ["Distractor control", "Note completion", "Section 3 detail", "Map labeling"][seed % 4];
    const accuracy = 50 + (seed % 18);

    return {
      snapshotItems: [
        { label: "Weak Area", value: focusArea },
        { label: "Accuracy", value: `${accuracy}%` },
        { label: "Common Errors", value: "fast audio, distractors" },
        { label: "Last Review", value: "Listening timed drill" },
      ],
      recommendations: [
        `AI suggests focused listening work on ${focusArea.toLowerCase()} before answer selection is locked.`,
        "The next priority is catching key details accurately when the speaker pace increases.",
        "The student should repeat short listening sets with immediate correction after every mistake cluster.",
      ],
    };
  }

  if (selectedTestType === "Reading") {
    const focusArea = isReadingRelated(weakAreaLower)
      ? toTitleCase(weakArea)
      : ["Inference questions", "Matching headings", "Pace control", "Detail matching"][seed % 4];
    const accuracy = 56 + (seed % 16);

    return {
      snapshotItems: [
        { label: "Weak Area", value: focusArea },
        { label: "Accuracy", value: `${accuracy}%` },
        { label: "Common Errors", value: "trap options, rushed scanning" },
        { label: "Last Review", value: "Passage timing review" },
      ],
      recommendations: [
        `AI suggests improving reading control on ${focusArea.toLowerCase()} with exact text evidence.`,
        "The next priority is keeping accuracy stable in the final passage under time pressure.",
        "The student should review why near-correct answers fail so elimination gets sharper.",
      ],
    };
  }

  if (selectedTestType === "Writing Task 1") {
    const focusArea = isWritingTask1Related(weakAreaLower)
      ? toTitleCase(weakArea)
      : ["Overview control", "Key feature selection", "Comparison language", "Trend grouping"][seed % 4];
    const averageBand = safeBand !== null ? clampBandScore(Math.max(5.0, safeBand - 0.5)) : null;

    return {
      layout: "writing",
      topItems: [
        { label: "Average score", value: averageBand?.toFixed(1) ?? "TBD" },
        { label: "Weak areas", value: buildWritingWeakAreas(selectedTestType, focusArea, seed) },
      ],
      rubricItems: buildWritingRubricItems(selectedTestType, averageBand, seed),
      recommendations: [
        "AI suggests stronger overview writing before supporting data points are introduced.",
        "The next priority is choosing and grouping the most important features instead of listing everything.",
        "The student should practice comparison phrases so trend changes sound precise and controlled.",
      ],
    };
  }

  const focusArea = isWritingTask2Related(weakAreaLower)
    ? toTitleCase(weakArea)
    : ["Cohesion", "Idea support", "Conclusion strength", "Argument balance"][seed % 4];
  const averageBand = safeBand !== null ? clampBandScore(safeBand) : null;

  return {
    layout: "writing",
    topItems: [
      { label: "Average score", value: averageBand?.toFixed(1) ?? "TBD" },
      { label: "Weak areas", value: buildWritingWeakAreas(selectedTestType, focusArea, seed) },
    ],
    rubricItems: buildWritingRubricItems(selectedTestType, averageBand, seed),
    recommendations: [
      `AI suggests improving ${focusArea.toLowerCase()} so arguments develop more clearly from point to support.`,
      "The next priority is adding deeper explanation after each main claim instead of moving on too early.",
      "The student should review model essays to strengthen flow and reduce repeated linking language.",
    ],
  };
}

function getGeneratedPerformanceHistory(student) {
  const seed = Array.from(student.id).reduce((total, char) => total + char.charCodeAt(0), 0);
  const [primaryTask, secondaryTask] = getPerformanceTaskLabels(student);
  const historyTemplates = [
    { label: "Full mock test", total: null, detail: "Completed this week" },
    { label: primaryTask, total: 15, detail: `Completed ${getRelativeSubmissionTime(student)}` },
    { label: secondaryTask, total: 12, detail: "Completed 1d ago" },
    { label: "Section speed drill", total: 10, detail: "Completed 2d ago" },
    { label: "Mistake review set", total: 14, detail: "Completed 3d ago" },
    { label: "Target score checkpoint", total: 20, detail: "Completed 4d ago" },
    { label: `${primaryTask} retake`, total: 15, detail: "Completed 5d ago" },
    { label: "Vocabulary reinforcement", total: 18, detail: "Completed 6d ago" },
    { label: "Teacher assigned quiz", total: 12, detail: "Completed 1w ago" },
    { label: "Weekly progress review", total: 16, detail: "Completed 8d ago" },
  ];

  return historyTemplates.map((item, index) => {
    if (item.total === null) {
      return {
        label: item.label,
        value: `${student.currentBand ?? student.band ?? student.score ?? "TBD"} overall`,
        detail: item.detail,
      };
    }

    const minCorrect = Math.max(4, Math.floor(item.total * 0.45));
    const maxCorrect = Math.max(minCorrect, item.total - 1);
    const correct = minCorrect + ((seed + index * 3) % (maxCorrect - minCorrect + 1));

    return {
      label: item.label,
      value: `${correct}/${item.total}`,
      detail: item.detail,
    };
  });
}

const performanceHistoryOverrides = {
  "amina-n": [
    {
      label: "Full mock test",
      value: "6.5 overall",
      detail: "Completed this week",
    },
    {
      label: "Listening multiple choice set",
      value: "8/15",
      detail: "Completed 8h ago",
    },
    {
      label: "Fast listening numbers drill",
      value: "6/12",
      detail: "Completed 1d ago",
    },
    {
      label: "Section 2 note completion",
      value: "9/14",
      detail: "Completed 2d ago",
    },
    {
      label: "Map labeling sprint",
      value: "7/10",
      detail: "Completed 3d ago",
    },
    {
      label: "Distractor recognition set",
      value: "11/16",
      detail: "Completed 4d ago",
    },
    {
      label: "Fast speaker shadow drill",
      value: "8/12",
      detail: "Completed 5d ago",
    },
    {
      label: "Section 3 multiple choice retake",
      value: "10/15",
      detail: "Completed 6d ago",
    },
    {
      label: "Number trap correction set",
      value: "9/13",
      detail: "Completed 1w ago",
    },
    {
      label: "Teacher assigned listening quiz",
      value: "8/12",
      detail: "Completed 8d ago",
    },
  ],
};

function resolveRubricLabel(label, tRubric) {
  const map = {
    "Average score": tRubric("averageScore"),
    "Weak areas": tRubric("weakAreas"),
    "Weak Area": tRubric("weakArea"),
    "Accuracy": tRubric("accuracy"),
    "Common Errors": tRubric("commonErrors"),
    "Last Review": tRubric("lastReview"),
    "Coherence and Cohesion": tRubric("coherenceCohesion"),
    "Lexical resource": tRubric("lexicalResource"),
    "Grammatical Range": tRubric("grammaticalRange"),
    "Task Achievement": tRubric("taskAchievement"),
  };
  return map[label] || label;
}

function TeacherStudentDetailPage() {
  const { language = "en" } = useLanguage();
  const t = (key) => teacherTranslations.studentDetail[key]?.[language] || teacherTranslations.studentDetail[key]?.en;
  const tRubric = (key) => teacherTranslations.studentDetail.rubrics[key]?.[language] || teacherTranslations.studentDetail.rubrics[key]?.en;
  const tSkill = (key) => teacherTranslations.studentDetail.skills[key]?.[language] || teacherTranslations.studentDetail.skills[key]?.en;
  const location = useLocation();
  const { studentId } = useParams();
  const routedStudent = location.state?.studentData;
  const student = routedStudent ?? teacherStudents.find((item) => item.id === studentId) ?? teacherStudents[0];
  const defaultTestType = getDefaultTestType(student);
  const [selectedTestTypes, setSelectedTestTypes] = useState(() => ({
    [student.id]: defaultTestType,
  }));
  const [filterState, setFilterState] = useState(() => ({
    studentId: student.id,
    isOpen: false,
  }));
  const [messageDrafts, setMessageDrafts] = useState({});
  const [lastSentMessages, setLastSentMessages] = useState({});
  const [realAttempts, setRealAttempts] = useState([]);
  const [isLoadingAttempts, setIsLoadingAttempts] = useState(false);
  const [selectedAttemptDetail, setSelectedAttemptDetail] = useState(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [isDetailModalOpen, setIsDetailModalOpen] = useState(false);
  const filterRef = useRef(null);

  // Phone Exemption state
  const [phoneExemption, setPhoneExemption] = useState(null);
  const [isExemptionModalOpen, setIsExemptionModalOpen] = useState(false);
  const [selectedExemptionMode, setSelectedExemptionMode] = useState("default"); // 'default' | 'temporary_4h' | 'permanent_7d'
  const [isUpdatingExemption, setIsUpdatingExemption] = useState(false);
  const [exemptionSuccessMsg, setExemptionSuccessMsg] = useState("");
  const trExempt = teacherTranslations.phoneExemption;

  useEffect(() => {
    let isMounted = true;
    const targetStudentId = student.id || studentId;
    if (!targetStudentId) return;

    setIsLoadingAttempts(true);
    getTeacherStudentDirectoryAttempts(targetStudentId)
      .then((res) => {
        if (isMounted && res?.attempts) {
          setRealAttempts(res.attempts);
        }
      })
      .catch((err) => {
        console.warn("Could not load real attempts for student", err);
      })
      .finally(() => {
        if (isMounted) setIsLoadingAttempts(false);
      });

    return () => {
      isMounted = false;
    };
  }, [student.id, studentId]);

  const handleOpenAttemptDetail = async (attempt) => {
    const targetStudentId = student.id || studentId;
    if (!attempt?.id || !targetStudentId) return;

    setIsDetailModalOpen(true);
    setIsLoadingDetail(true);
    setDetailError("");
    setSelectedAttemptDetail({
      basic: attempt,
    });

    try {
      const detail = await getTeacherStudentAttemptDetail(targetStudentId, attempt.id);
      setSelectedAttemptDetail(detail);
    } catch (err) {
      console.error("Failed to load attempt detail", err);
      setDetailError(err.message || "Could not load attempt details.");
    } finally {
      setIsLoadingDetail(false);
    }
  };
  const handleSavePhoneExemption = async () => {
    const targetStudentId = student.id || studentId;
    if (!targetStudentId) return;

    setIsUpdatingExemption(true);
    setExemptionSuccessMsg("");
    try {
      const res = await setStudentPhoneExemption(targetStudentId, selectedExemptionMode);
      if (res?.phoneExemption) {
        setPhoneExemption(res.phoneExemption);
      }
      setExemptionSuccessMsg(trExempt.updateSuccess?.[language] || trExempt.updateSuccess?.en);
      setTimeout(() => {
        setIsExemptionModalOpen(false);
        setExemptionSuccessMsg("");
      }, 1200);
    } catch (err) {
      console.error("Failed to update phone exemption:", err);
      alert(err.message || "Failed to update phone exemption");
    } finally {
      setIsUpdatingExemption(false);
    }
  };

  const studentEmail = buildStudentEmail(student);
  const scoreMetrics = getStudentScoreMetrics(student);
  const studentPerformanceHistory = performanceHistoryOverrides[student.id] ?? getGeneratedPerformanceHistory(student);
  const selectedTestType = selectedTestTypes[student.id] ?? defaultTestType;
  const isFilterOpen = filterState.studentId === student.id ? filterState.isOpen : false;
  const messageDraft = messageDrafts[student.id] ?? "";
  const lastSentMessage = lastSentMessages[student.id] ?? "";
  const studentTestTypeProfile = getStudentTestTypeProfile(student, selectedTestType);
  const studentRecommendations = studentTestTypeProfile.recommendations;
  const studentInfoPanel = {
    eyebrow: t("info") || "Info",
    title: t("performanceSnapshot") || "Performance snapshot",
    layout: studentTestTypeProfile.layout ?? "default",
    items: studentTestTypeProfile.snapshotItems ?? [],
    topItems: studentTestTypeProfile.topItems ?? [],
    rubricItems: studentTestTypeProfile.rubricItems ?? [],
  };

  useEffect(() => {
    if (!isFilterOpen) {
      return undefined;
    }

    function handlePointerDown(event) {
      if (filterRef.current && !filterRef.current.contains(event.target)) {
        setFilterState({
          studentId: student.id,
          isOpen: false,
        });
      }
    }

    window.addEventListener("pointerdown", handlePointerDown);

    return () => {
      window.removeEventListener("pointerdown", handlePointerDown);
    };
  }, [isFilterOpen, student.id]);

  const handleSendMessage = () => {
    const trimmedMessage = messageDraft.trim();
    if (!trimmedMessage) {
      return;
    }

    const sentAtLabel = new Intl.DateTimeFormat("en-GB", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    }).format(new Date());

    setLastSentMessages((current) => ({
      ...current,
      [student.id]: `(${sentAtLabel}): ${trimmedMessage}`,
    }));
    setMessageDrafts((current) => ({
      ...current,
      [student.id]: "",
    }));
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.26em] text-slate-500">
          Student detail
        </p>
      </div>

      <section className="relative overflow-hidden border border-dashed border-slate-700/90 bg-gradient-to-br from-[#062316] via-[#050505] to-[#061421] p-6">
        <div className="pointer-events-none absolute inset-0 opacity-35 [background-image:linear-gradient(to_right,rgba(148,163,184,0.2)_1px,transparent_1px),linear-gradient(to_bottom,rgba(148,163,184,0.16)_1px,transparent_1px)] [background-size:28px_28px]" />
        <div className="relative flex flex-col gap-5 xl:flex-row xl:items-start xl:justify-between">
          <div className="space-y-3">
            <h2 className="mt-3 text-3xl font-semibold tracking-[-0.05em] text-white">
              {student.name}
            </h2>
            <p className="text-sm font-medium text-white/65">
              {studentEmail}
            </p>
            {/* Phone Exemption Status Badge */}
            <div className="pt-1 flex items-center gap-3">
              <span className="inline-flex items-center gap-1.5 border border-white/20 bg-white/10 px-2.5 py-1 text-xs font-semibold text-white">
                <Smartphone className="h-3.5 w-3.5 text-emerald-400" />
                {phoneExemption?.isExempt && phoneExemption?.exemptUntil && new Date(phoneExemption.exemptUntil) > new Date()
                  ? phoneExemption.exemptionType === "permanent"
                    ? (trExempt.exemptPermanent?.[language] || trExempt.exemptPermanent?.en)
                    : (trExempt.exemptTemporary?.[language] || trExempt.exemptTemporary?.en)
                  : (trExempt.defaultRequired?.[language] || trExempt.defaultRequired?.en)}
              </span>
              <button
                type="button"
                onClick={() => {
                  setSelectedExemptionMode(
                    phoneExemption?.isExempt && phoneExemption?.exemptUntil && new Date(phoneExemption.exemptUntil) > new Date()
                      ? (phoneExemption.exemptionType === "permanent" ? "permanent_7d" : "temporary_4h")
                      : "default"
                  );
                  setIsExemptionModalOpen(true);
                }}
                className="inline-flex items-center gap-1 border border-emerald-500/50 bg-emerald-500/20 px-2.5 py-1 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/30 transition-colors"
              >
                {trExempt.changeStatus?.[language] || trExempt.changeStatus?.en}
              </button>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] sm:items-center">
            <div className="border border-white/10 bg-white/[0.08] px-5 py-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-white/45">
                Previous week avg
              </p>
              <p className="mt-2 text-3xl font-semibold tracking-[-0.05em] text-white">
                {scoreMetrics.previousAverageScore?.toFixed(1) ?? "TBD"}
              </p>
            </div>

            <div className="flex items-center justify-center px-2">
              <div className="flex items-center justify-center">
                {scoreMetrics.direction === "up" ? (
                  <ArrowUpRight className="h-8 w-8 text-emerald-400" />
                ) : scoreMetrics.direction === "down" ? (
                  <ArrowDownRight className="h-8 w-8 text-rose-700" />
                ) : (
                  <ArrowRight className="h-8 w-8 text-slate-700" />
                )}
              </div>
            </div>

            <div className="border border-white/10 bg-white/[0.08] px-5 py-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-white/45">
                Current score
              </p>
              <p className="mt-2 text-3xl font-semibold tracking-[-0.05em] text-white">
                {scoreMetrics.averageScore?.toFixed(1) ?? "TBD"}
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
        <div className="flex h-full flex-col gap-2">
          <p className="px-1 text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">
            {t("performanceHistory") || "Performance history"}
          </p>
          <PanelShell className="flex h-[30rem] flex-col">
            <SectionTitle
              title={t("taskHistory") || "Task history"}
              className="h-[5rem] !py-0 border-b-slate-950 bg-slate-950 sm:!items-center sm:!justify-between"
              titleClassName="text-white"
            />
            <div className="max-h-[30rem] flex-1 space-y-3 overflow-y-auto px-5 pt-5">
              {isLoadingAttempts ? (
                <div className="flex h-32 items-center justify-center text-sm text-slate-400">
                  {t("loadingDetail") || "Loading..."}
                </div>
              ) : realAttempts.length > 0 ? (
                realAttempts.map((item) => (
                  <div
                    className="group min-h-[5rem] cursor-pointer border border-slate-200/80 bg-white p-4 transition-all duration-200 hover:border-slate-900 hover:bg-slate-50 hover:shadow-sm"
                    key={item.id}
                    onClick={() => handleOpenAttemptDetail(item)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        handleOpenAttemptDetail(item);
                      }
                    }}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <p className="text-sm font-semibold text-slate-950 group-hover:text-slate-900">
                        {item.taskLabel}
                      </p>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">{item.scoreDisplay}</span>
                        <ArrowRight className="h-4 w-4 text-slate-400 transition-transform group-hover:translate-x-0.5 group-hover:text-slate-900" />
                      </div>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
                      <span>
                        {item.submittedAt
                          ? new Intl.DateTimeFormat("en-GB", {
                              month: "short",
                              day: "numeric",
                              hour: "2-digit",
                              minute: "2-digit",
                            }).format(new Date(item.submittedAt))
                          : "Recently"}
                      </span>
                      {item.totalTimeSpentSeconds > 0 && (
                        <span>
                          {Math.floor(item.totalTimeSpentSeconds / 60)}m {item.totalTimeSpentSeconds % 60}s
                        </span>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                studentPerformanceHistory.map((item) => (
                  <div
                    className="min-h-[5rem] border border-slate-200/80 bg-white p-4 transition-colors duration-200"
                    key={item.label}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <p className="text-sm font-semibold text-slate-950">{resolveRubricLabel(item.label, tRubric)}</p>
                      <span className="text-sm font-semibold text-slate-900">{item.value}</span>
                    </div>
                    <p className="mt-2 text-sm text-slate-600">{item.detail}</p>
                  </div>
                ))
              )}
            </div>
          </PanelShell>
        </div>

        <div className="flex h-full flex-col gap-2">
          <p className="px-1 text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">
            {studentInfoPanel.eyebrow}
          </p>
          <PanelShell className="flex h-[30rem] flex-col">
            <SectionTitle
              title={studentInfoPanel.title}
              copy={studentInfoPanel.copy}
              className="h-[5rem] !py-0 border-b-slate-950 bg-slate-950 sm:!items-center sm:!justify-between"
              titleClassName="text-white"
              copyClassName="text-slate-300"
              action={(
                <div className="relative" ref={filterRef}>
                  <button
                    className="inline-flex min-w-[13rem] items-center justify-between gap-4 rounded-none bg-white px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-950 transition-colors"
                    onClick={() =>
                      setFilterState((current) => ({
                        studentId: student.id,
                        isOpen: current.studentId === student.id ? !current.isOpen : true,
                      }))}
                    type="button"
                  >
                    <span>{selectedTestType === "Listening" ? (tSkill("listening") || "Listening") : selectedTestType === "Reading" ? (tSkill("reading") || "Reading") : selectedTestType === "Writing Task 1" ? (tSkill("writingTask1") || "Writing Task 1") : selectedTestType === "Writing Task 2" ? (tSkill("writingTask2") || "Writing Task 2") : selectedTestType}</span>
                    <ChevronDown
                      className={`h-4 w-4 shrink-0 text-slate-500 transition-transform duration-200 ease-out ${
                        isFilterOpen ? "rotate-180" : "rotate-0"
                      }`}
                    />
                  </button>
                  {isFilterOpen ? (
                    <div className="absolute right-0 top-full z-20 mt-2 min-w-full bg-slate-950 shadow-[0_20px_60px_-40px_rgba(15,23,42,0.8)]">
                      {performanceFilterOptions.map((option) => (
                        <button
                          className="flex w-full items-center justify-between rounded-none bg-slate-950 px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.16em] text-white transition-colors hover:bg-white hover:text-slate-950 focus:bg-white focus:text-slate-950"
                          key={option}
                          onClick={() => {
                            setSelectedTestTypes((current) => ({
                              ...current,
                              [student.id]: option,
                            }));
                            setFilterState({
                              studentId: student.id,
                              isOpen: false,
                            });
                          }}
                          type="button"
                        >
                          <span>{option === "Listening" ? (tSkill("listening") || "Listening") : option === "Reading" ? (tSkill("reading") || "Reading") : option === "Writing Task 1" ? (tSkill("writingTask1") || "Writing Task 1") : option === "Writing Task 2" ? (tSkill("writingTask2") || "Writing Task 2") : option}</span>
                        </button>
                      ))}
                    </div>
                  ) : null}
                </div>
              )}
            />
            <div className={`${
              studentInfoPanel.layout === "writing"
                ? "flex-1 overflow-hidden px-3 pb-3 pt-3"
                : "max-h-[30rem] space-y-3 overflow-y-auto px-5 pt-5"
            }`}>
              {studentInfoPanel.layout === "writing" ? (
                <div className="grid h-full gap-1.5 md:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)]">
                  <div className="grid h-full gap-1.5 md:grid-rows-[minmax(0,1fr)_minmax(0,3fr)]">
                    {studentInfoPanel.topItems.map((item) => (
                      <div
                        className={`flex flex-col gap-2 overflow-hidden border border-slate-200/80 bg-slate-50/70 p-2.5 ${
                          item.label === "Average score"
                            ? "h-[calc(100%-4px)] self-start"
                            : item.label === "Weak areas"
                              ? "h-[calc(100%+4px)] self-end"
                              : "h-full"
                        }`}
                        key={item.label}
                      >
                        <p className="text-[10px] uppercase leading-tight tracking-[0.14em] text-slate-500">{resolveRubricLabel(item.label, tRubric)}</p>
                        <p className={`font-semibold text-slate-900 ${
                          item.label === "Average score"
                            ? "text-[1.8rem] tracking-[-0.05em]"
                            : "text-sm leading-5"
                        }`}>
                          {item.value}
                        </p>
                      </div>
                    ))}
                  </div>

                  <div className="grid h-full gap-1.5 md:grid-rows-[repeat(4,minmax(0,1fr))]">
                    {studentInfoPanel.rubricItems.map((item) => (
                      <div className="flex h-full flex-col gap-1.5 overflow-hidden border border-slate-200/80 bg-slate-50/70 p-2.5" key={item.label}>
                        <p className="text-[10px] uppercase leading-tight tracking-[0.14em] text-slate-500">{resolveRubricLabel(item.label, tRubric)}</p>
                        <p className="text-[1.45rem] font-semibold tracking-[-0.04em] text-slate-900">{item.value}</p>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                studentInfoPanel.items.map((item) => (
                  <div className="min-h-[5rem] border border-slate-200/80 bg-slate-50/70 p-4" key={item.label}>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">{resolveRubricLabel(item.label, tRubric)}</p>
                    <p className="mt-2 text-sm font-semibold text-slate-900">{item.value}</p>
                  </div>
                ))
              )}
            </div>
          </PanelShell>
        </div>
      </section>

      <div className="space-y-2">
        <p className="px-1 text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">
          {t("recommendations") || "Recommendations"}
        </p>
        <PanelShell>
          <SectionTitle
            title={t("aiSuggestions") || "AI improvement suggestions"}
            className="border-b-slate-950 bg-slate-950"
            titleClassName="text-white"
          />
          <div className="grid gap-4 p-5 md:grid-cols-3">
            {studentRecommendations.map((recommendation) => (
              <div className="border border-slate-200/80 bg-slate-50/70 p-4" key={recommendation}>
                <p className="text-sm leading-7 text-slate-700">{recommendation}</p>
              </div>
            ))}
          </div>
        </PanelShell>
      </div>

      <div className="space-y-3">
        <p className="px-1 text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">
          {t("messaging") || "Messaging"}
        </p>
        <PanelShell>
          <div className="border-b border-slate-950 bg-slate-950 px-5 py-5">
            <p className="text-xs font-semibold uppercase tracking-[0.28em] text-white">
              {t("sendMessageToStudent") || "Send message to student"}
            </p>
          </div>

          <div className="space-y-4 p-5">
            <textarea
              className="min-h-32 w-full resize-none border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm text-slate-700 outline-none transition-colors duration-200 placeholder:text-slate-400 focus:border-slate-400 focus:bg-white"
              onChange={(event) =>
                setMessageDrafts((current) => ({
                  ...current,
                  [student.id]: event.target.value,
                }))}
              placeholder={(t("typeMessagePlaceholder") || "Type a message for {name}.").replace("{name}", student.name)}
              value={messageDraft}
            />

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="text-sm text-slate-500">
                {lastSentMessage ? (t("lastMessage") || "Last message {message}").replace("{message}", lastSentMessage) : (t("noMessageSentYet") || "No student message sent yet.")}
              </div>
              <button
                className="inline-flex items-center justify-center gap-2 border border-slate-950 bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-slate-800"
                onClick={handleSendMessage}
                type="button"
              >
                <Send className="h-4 w-4" />
                {t("sendMessage") || "Send message"}
              </button>
            </div>
          </div>
        </PanelShell>
      </div>

      {/* Attempt Detail Modal */}
      {/* Phone Exemption Modal */}
      {isExemptionModalOpen && typeof document !== "undefined"
        ? createPortal(
            <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-slate-950/40 backdrop-blur-xl px-4">
          <div className="w-full max-w-lg border border-slate-200 bg-white p-6 shadow-2xl text-left">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2 text-slate-900 font-bold text-base">
                <Smartphone className="h-5 w-5 text-emerald-600" />
                <span>{trExempt.modalTitle?.[language] || trExempt.modalTitle?.en}</span>
              </div>
              <button
                type="button"
                onClick={() => setIsExemptionModalOpen(false)}
                className="text-slate-400 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-3">
              <label
                className={`flex items-start gap-3 border p-3.5 cursor-pointer transition-all ${
                  selectedExemptionMode === "default"
                    ? "border-emerald-600 bg-emerald-50/40"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <input
                  type="radio"
                  name="exemptionMode"
                  value="default"
                  checked={selectedExemptionMode === "default"}
                  onChange={() => setSelectedExemptionMode("default")}
                  className="mt-0.5"
                />
                <div>
                  <p className="text-xs font-bold text-slate-900">
                    {trExempt.defaultRequired?.[language] || trExempt.defaultRequired?.en}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Students must scan QR code with their mobile phone and keep lock screen active during exam.
                  </p>
                </div>
              </label>

              <label
                className={`flex items-start gap-3 border p-3.5 cursor-pointer transition-all ${
                  selectedExemptionMode === "temporary_4h"
                    ? "border-emerald-600 bg-emerald-50/40"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <input
                  type="radio"
                  name="exemptionMode"
                  value="temporary_4h"
                  checked={selectedExemptionMode === "temporary_4h"}
                  onChange={() => setSelectedExemptionMode("temporary_4h")}
                  className="mt-0.5"
                />
                <div>
                  <p className="text-xs font-bold text-slate-900">
                    {trExempt.exemptTemporary?.[language] || trExempt.exemptTemporary?.en}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Permits the student to start tests immediately on PC without a phone for 4 hours.
                  </p>
                </div>
              </label>

              <label
                className={`flex items-start gap-3 border p-3.5 cursor-pointer transition-all ${
                  selectedExemptionMode === "permanent_7d"
                    ? "border-amber-600 bg-amber-50/40"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <input
                  type="radio"
                  name="exemptionMode"
                  value="permanent_7d"
                  checked={selectedExemptionMode === "permanent_7d"}
                  onChange={() => setSelectedExemptionMode("permanent_7d")}
                  className="mt-0.5"
                />
                <div>
                  <p className="text-xs font-bold text-slate-900">
                    {trExempt.exemptPermanent?.[language] || trExempt.exemptPermanent?.en}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Permits the student to start tests without a phone.
                  </p>
                </div>
              </label>

              {/* Warning Modal Banner if 7 days selected */}
              {selectedExemptionMode === "permanent_7d" ? (
                <div className="border border-amber-300 bg-amber-50 p-3 flex items-start gap-2.5">
                  <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                  <div className="text-xs text-amber-900">
                    <p className="font-bold">
                      {trExempt.warningPermanentTitle?.[language] || trExempt.warningPermanentTitle?.en}
                    </p>
                    <p className="mt-0.5 leading-relaxed text-[11px]">
                      {trExempt.warningPermanentText?.[language] || trExempt.warningPermanentText?.en}
                    </p>
                  </div>
                </div>
              ) : null}

              {exemptionSuccessMsg ? (
                <div className="border border-emerald-300 bg-emerald-50 p-2 text-center text-xs font-semibold text-emerald-800">
                  {exemptionSuccessMsg}
                </div>
              ) : null}
            </div>

            <div className="mt-5 flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
              <button
                type="button"
                onClick={() => setIsExemptionModalOpen(false)}
                className="border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                {trExempt.cancelBtn?.[language] || trExempt.cancelBtn?.en}
              </button>
              <button
                type="button"
                disabled={isUpdatingExemption}
                onClick={handleSavePhoneExemption}
                className="bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {isUpdatingExemption ? "..." : (trExempt.confirmBtn?.[language] || trExempt.confirmBtn?.en)}
              </button>
            </div>
          </div>
        </div>,
        document.body
      ) : null}

      {isDetailModalOpen && typeof document !== "undefined"
        ? createPortal(
            <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-slate-950/40 p-4 backdrop-blur-xl">
          <div className="relative flex max-h-[90vh] w-full max-w-4xl flex-col border border-slate-200 bg-white shadow-2xl">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-slate-950 bg-slate-950 px-6 py-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
                  {t("attemptDetail") || "Attempt Detail"}
                </p>
                <h3 className="mt-1 text-base font-semibold text-white">
                  {selectedAttemptDetail?.readableTitle ||
                    selectedAttemptDetail?.activeAttempt?.taskLabel ||
                    selectedAttemptDetail?.basic?.taskLabel ||
                    "Task Attempt"}
                </h3>
              </div>
              <button
                className="rounded-none border border-white/20 p-2 text-white/80 transition-colors hover:bg-white hover:text-slate-950"
                onClick={() => {
                  setIsDetailModalOpen(false);
                  setSelectedAttemptDetail(null);
                }}
                type="button"
                aria-label="Close"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Modal Content */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {isLoadingDetail ? (
                <div className="flex h-48 flex-col items-center justify-center gap-3 text-slate-500">
                  <Clock className="h-6 w-6 animate-spin text-slate-400" />
                  <p className="text-sm font-medium">{t("loadingDetail") || "Loading attempt details..."}</p>
                </div>
              ) : detailError ? (
                <div className="border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
                  {detailError}
                </div>
              ) : selectedAttemptDetail ? (
                (() => {
                  const attempt = selectedAttemptDetail.activeAttempt || selectedAttemptDetail.basic || {};
                  const evalData =
                    selectedAttemptDetail.detailSummary?.evaluation ||
                    attempt.payload?.evaluation ||
                    attempt.payloadSummary?.evaluation ||
                    {};
                  const writingAnalysis = attempt.writingAnalysis || attempt.payload?.analysis || {};
                  const isWriting =
                    String(attempt.taskType || "").includes("writing") ||
                    selectedAttemptDetail.taskCategory === "writing_task1" ||
                    selectedAttemptDetail.taskCategory === "writing_task2";

                  // Extract all answer items (answers + incorrect items)
                  const answerItems = Array.isArray(evalData.answerItems)
                    ? evalData.answerItems
                    : Array.isArray(attempt.payload?.answerItems)
                      ? attempt.payload.answerItems
                      : Array.isArray(evalData.incorrectItems)
                        ? evalData.incorrectItems
                        : [];

                  const totalQuestions =
                    evalData.totalQuestions ||
                    attempt.score?.totalQuestions ||
                    answerItems.length ||
                    0;
                  const correctCount =
                    evalData.correctCount !== undefined && evalData.correctCount !== null
                      ? evalData.correctCount
                      : attempt.score?.correctCount !== undefined && attempt.score?.correctCount !== null
                        ? attempt.score.correctCount
                        : answerItems.filter((i) => i.isCorrect).length;
                  const scoreBand =
                    attempt.score?.band ||
                    evalData.band ||
                    writingAnalysis.overallBand ||
                    null;

                  return (
                    <div className="space-y-6">
                      {/* Top Metric Cards */}
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <div className="border border-slate-200/80 bg-slate-50 p-3.5">
                          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                            {scoreBand !== null ? "Band Score" : t("status") || "Score"}
                          </p>
                          <p className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
                            {scoreBand !== null
                              ? `${Number(scoreBand).toFixed(1)} band`
                              : `${correctCount} / ${totalQuestions}`}
                          </p>
                        </div>

                        <div className="border border-slate-200/80 bg-slate-50 p-3.5">
                          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                            {t("correct") || "Correct / Total"}
                          </p>
                          <p className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
                            {correctCount} <span className="text-sm font-normal text-slate-500">/ {totalQuestions}</span>
                          </p>
                        </div>

                        <div className="border border-slate-200/80 bg-slate-50 p-3.5">
                          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                            {t("timeSpent") || "Time spent"}
                          </p>
                          <p className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
                            {attempt.totalTimeSpentSeconds
                              ? `${Math.floor(attempt.totalTimeSpentSeconds / 60)}m ${attempt.totalTimeSpentSeconds % 60}s`
                              : "-"}
                          </p>
                        </div>

                        <div className="border border-slate-200/80 bg-slate-50 p-3.5">
                          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                            Submitted
                          </p>
                          <p className="mt-1 text-sm font-semibold text-slate-800">
                            {attempt.submittedAt
                              ? new Intl.DateTimeFormat("en-GB", {
                                  month: "short",
                                  day: "numeric",
                                  hour: "2-digit",
                                  minute: "2-digit",
                                }).format(new Date(attempt.submittedAt))
                              : "Recently"}
                          </p>
                        </div>
                      </div>

                      {/* Writing Task Specifics */}
                      {isWriting && (
                        <div className="space-y-4">
                          {/* Criteria scores */}
                          {writingAnalysis.criteriaScores && Object.keys(writingAnalysis.criteriaScores).length > 0 && (
                            <div className="border border-slate-200/80 bg-white p-4">
                              <h4 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-600 mb-3">
                                Rubric Breakdown
                              </h4>
                              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                                {Object.entries(writingAnalysis.criteriaScores).map(([criteria, scoreVal]) => (
                                  <div className="border border-slate-100 bg-slate-50 p-2.5" key={criteria}>
                                    <p className="text-[10px] uppercase tracking-wider text-slate-500">
                                      {criteria.replace(/([A-Z])/g, " $1")}
                                    </p>
                                    <p className="mt-1 text-lg font-bold text-slate-900">
                                      {typeof scoreVal === "object" ? scoreVal?.band || scoreVal?.score || "-" : scoreVal}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Student essay text */}
                          {(attempt.payload?.text || attempt.payload?.submission?.text || attempt.payload?.essayText) && (
                            <div className="border border-slate-200/80 bg-white p-4">
                              <div className="flex items-center justify-between mb-2">
                                <h4 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-600">
                                  {t("writingResponse") || "Student Essay Response"}
                                </h4>
                                {writingAnalysis.wordsCount && (
                                  <span className="text-xs font-medium text-slate-500">
                                    {writingAnalysis.wordsCount} {t("wordsCount") || "words"}
                                  </span>
                                )}
                              </div>
                              <div className="max-h-60 overflow-y-auto whitespace-pre-wrap border border-slate-100 bg-slate-50/70 p-3.5 text-sm leading-relaxed text-slate-800 font-sans">
                                {attempt.payload?.text || attempt.payload?.submission?.text || attempt.payload?.essayText}
                              </div>
                            </div>
                          )}

                          {/* AI feedback / summary */}
                          {(writingAnalysis.summary || writingAnalysis.diagnosis?.generalFeedback) && (
                            <div className="border border-slate-200/80 bg-white p-4">
                              <h4 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-600 mb-2">
                                {t("aiFeedback") || "AI Evaluation & Feedback"}
                              </h4>
                              <p className="text-sm leading-relaxed text-slate-700">
                                {writingAnalysis.summary || writingAnalysis.diagnosis?.generalFeedback}
                              </p>
                            </div>
                          )}
                        </div>
                      )}

                      {/* Reading / Listening Question Answers Breakdown */}
                      {!isWriting && answerItems.length > 0 && (
                        <div className="border border-slate-200/80 bg-white p-4">
                          <h4 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-600 mb-3">
                            {t("submittedAnswers") || "Question Breakdown & Answers"}
                          </h4>
                          <div className="overflow-x-auto border border-slate-200">
                            <table className="min-w-full border-collapse text-left text-sm">
                              <thead className="bg-slate-50 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                                <tr>
                                  <th className="border-b border-r border-slate-200 px-3 py-2.5 w-16 text-center">
                                    {t("question") || "Q#"}
                                  </th>
                                  <th className="border-b border-r border-slate-200 px-4 py-2.5">
                                    {t("studentAnswer") || "Student's Answer"}
                                  </th>
                                  <th className="border-b border-r border-slate-200 px-4 py-2.5">
                                    {t("correctAnswer") || "Correct Answer"}
                                  </th>
                                  <th className="border-b border-slate-200 px-3 py-2.5 text-center w-28">
                                    {t("status") || "Result"}
                                  </th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100">
                                {answerItems.map((item, idx) => {
                                  const qNum = item.questionNumber ?? idx + 1;
                                  const isCorrect = item.isCorrect === true;
                                  const studentAns = item.studentAnswer || item.userAnswer || "-";
                                  const accepted = Array.isArray(item.acceptedAnswers)
                                    ? item.acceptedAnswers.join(" / ")
                                    : item.acceptedAnswer || item.correctAnswer || "-";

                                  return (
                                    <tr
                                      key={`q-${qNum}-${idx}`}
                                      className={`transition-colors ${
                                        isCorrect ? "hover:bg-emerald-50/40" : "bg-rose-50/30 hover:bg-rose-50/60"
                                      }`}
                                    >
                                      <td className="border-r border-slate-200 px-3 py-2.5 text-center font-bold text-slate-900">
                                        {qNum}
                                      </td>
                                      <td
                                        className={`border-r border-slate-200 px-4 py-2.5 font-medium ${
                                          isCorrect ? "text-slate-900" : "text-rose-700 font-semibold"
                                        }`}
                                      >
                                        {studentAns}
                                      </td>
                                      <td className="border-r border-slate-200 px-4 py-2.5 text-slate-700 font-mono text-xs">
                                        {accepted}
                                      </td>
                                      <td className="px-3 py-2.5 text-center">
                                        {isCorrect ? (
                                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 bg-emerald-100/70 px-2 py-0.5">
                                            <CheckCircle2 className="h-3.5 w-3.5" />
                                            {t("correct") || "Correct"}
                                          </span>
                                        ) : (
                                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700 bg-rose-100/70 px-2 py-0.5">
                                            <XCircle className="h-3.5 w-3.5" />
                                            {t("incorrect") || "Incorrect"}
                                          </span>
                                        )}
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}

                      {/* Weak areas if detected */}
                      {selectedAttemptDetail.detailSummary?.weakAreas &&
                        selectedAttemptDetail.detailSummary.weakAreas.length > 0 && (
                          <div className="border border-slate-200/80 bg-white p-4">
                            <h4 className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-600 mb-2">
                              Missed Question Types
                            </h4>
                            <div className="flex flex-wrap gap-2">
                              {selectedAttemptDetail.detailSummary.weakAreas.map((area, i) => (
                                <span
                                  key={i}
                                  className="inline-flex items-center gap-1.5 border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-900"
                                >
                                  <span>{area.label}</span>
                                  <span className="font-bold text-amber-700">({area.incorrectCount} missed)</span>
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                    </div>
                  );
                })()
              ) : null}
            </div>

            {/* Modal Footer */}
            <div className="flex justify-end border-t border-slate-200 bg-slate-50 px-6 py-3">
              <button
                className="border border-slate-950 bg-slate-950 px-5 py-2 text-xs font-semibold uppercase tracking-[0.16em] text-white transition-colors hover:bg-slate-800 cursor-pointer"
                onClick={() => {
                  setIsDetailModalOpen(false);
                  setSelectedAttemptDetail(null);
                }}
                type="button"
              >
                {t("close") || "Close"}
              </button>
            </div>
          </div>
        </div>,
        document.body
      ) : null}
    </div>
  );
}

export default TeacherStudentDetailPage;
