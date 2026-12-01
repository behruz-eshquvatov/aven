const { getTeacherStudentDirectory } = require("../services/teacherStudentDirectoryService");
const { teacherCanAccessStudent } = require("../services/teacherAccessService");
const StudentTaskAttempt = require("../models/studentTaskAttemptModel");
const User = require("../models/userModel");
const {
  getResultGroupAttemptDetail,
  resolveAttemptTaskCategory,
  resolveGroupSourceType,
  buildTaskGroupId,
} = require("../services/resultsCenterService");

async function listTeacherStudents(req, res) {
  const payload = await getTeacherStudentDirectory({
    teacherId: String(req.auth?.userId || ""),
    query: req.query || {},
  });

  return res.json(payload);
}

async function getTeacherStudentAttempts(req, res) {
  const teacherId = String(req.auth?.userId || "");
  const studentId = String(req.params.studentId || "");

  const hasAccess = await teacherCanAccessStudent({ teacherId, studentId });
  if (!hasAccess) {
    return res.status(403).json({ message: "You do not have access to this student." });
  }

  const [studentUser, rawAttempts] = await Promise.all([
    User.findById(studentId, { fullName: 1, email: 1 }).lean(),
    StudentTaskAttempt.find({ studentUserId: studentId, status: "completed" })
      .sort({ submittedAt: -1, createdAt: -1 })
      .limit(100)
      .lean(),
  ]);

  if (!studentUser) {
    return res.status(404).json({ message: "Student not found." });
  }

  const attempts = rawAttempts.map((attempt) => {
    let scoreDisplay = "Completed";
    if (attempt.score?.band !== null && attempt.score?.band !== undefined) {
      scoreDisplay = `${Number(attempt.score.band).toFixed(1)} band`;
    } else if (
      attempt.score?.correctCount !== null &&
      attempt.score?.correctCount !== undefined &&
      attempt.score?.totalQuestions
    ) {
      scoreDisplay = `${attempt.score.correctCount}/${attempt.score.totalQuestions}`;
    } else if (attempt.score?.percentage !== null && attempt.score?.percentage !== undefined) {
      scoreDisplay = `${Math.round(attempt.score.percentage)}%`;
    }

    const taskTypeClean = String(attempt.taskType || "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    const label = attempt.taskLabel || taskTypeClean || "Task Attempt";

    return {
      id: String(attempt._id),
      taskType: attempt.taskType,
      taskRefId: attempt.taskRefId,
      taskLabel: label,
      scoreDisplay,
      score: attempt.score,
      submittedAt: attempt.submittedAt || attempt.createdAt,
      totalTimeSpentSeconds: attempt.totalTimeSpentSeconds || 0,
      attemptNumber: attempt.attemptNumber || 1,
      sourceType: attempt.sourceType || "",
      attemptCategory: attempt.attemptCategory || "additional",
    };
  });

  return res.json({
    studentId,
    studentName: studentUser.fullName,
    studentEmail: studentUser.email,
    count: attempts.length,
    attempts,
  });
}

async function getTeacherStudentAttemptDetail(req, res) {
  const teacherId = String(req.auth?.userId || "");
  const studentId = String(req.params.studentId || "");
  const attemptId = String(req.params.attemptId || "");

  const hasAccess = await teacherCanAccessStudent({ teacherId, studentId });
  if (!hasAccess) {
    return res.status(403).json({ message: "You do not have access to this student." });
  }

  const attemptDoc = await StudentTaskAttempt.findOne({
    _id: attemptId,
    studentUserId: studentId,
  }).lean();

  if (!attemptDoc) {
    return res.status(404).json({ message: "Attempt not found." });
  }

  try {
    const taskCategory = resolveAttemptTaskCategory(attemptDoc.taskType, attemptDoc.sourceType, attemptDoc.taskRefId);
    const groupSourceType = resolveGroupSourceType(taskCategory, attemptDoc.sourceType);
    const taskGroupId = buildTaskGroupId({
      taskCategory,
      sourceType: groupSourceType,
      taskRefId: attemptDoc.taskRefId,
    });

    const detailPayload = await getResultGroupAttemptDetail(studentId, {
      taskGroupId,
      attemptId: String(attemptDoc._id),
    });
    return res.json(detailPayload);
  } catch {
    // If results center helper fails or for non-standard attempts, return the full attempt document
    return res.json({
      activeAttempt: attemptDoc,
      task: {
        taskType: attemptDoc.taskType,
        taskRefId: attemptDoc.taskRefId,
        sourceType: attemptDoc.sourceType,
        title: attemptDoc.taskLabel || attemptDoc.taskType,
      },
    });
  }
}

async function setStudentPhoneExemption(req, res) {
  const teacherId = String(req.auth?.userId || "");
  const studentId = String(req.params.studentId || "");
  const { mode } = req.body || {}; // 'default' | 'temporary_4h' | 'permanent_7d'

  const hasAccess = await teacherCanAccessStudent({ teacherId, studentId });
  if (!hasAccess) {
    return res.status(403).json({ message: "You do not have access to this student." });
  }

  const studentUser = await User.findById(studentId, { email: 1, fullName: 1 }).lean();
  if (!studentUser) {
    return res.status(404).json({ message: "Student not found." });
  }

  const StudentProfile = require("../models/studentProfileModel");
  const normalizedEmail = String(studentUser.email).toLowerCase().trim();

  let isExempt = false;
  let exemptionType = "none";
  let exemptUntil = null;

  if (mode === "temporary_4h") {
    isExempt = true;
    exemptionType = "temporary";
    exemptUntil = new Date(Date.now() + 4 * 60 * 60 * 1000); // 4 hours
  } else if (mode === "permanent_7d") {
    isExempt = true;
    exemptionType = "permanent";
    exemptUntil = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000); // 7 days
  } else {
    // Default mode: phone required
    isExempt = false;
    exemptionType = "none";
    exemptUntil = null;
  }

  const profile = await StudentProfile.findOneAndUpdate(
    { studentId: normalizedEmail },
    {
      $set: {
        phoneExemption: {
          isExempt,
          exemptionType,
          exemptUntil,
          grantedByTeacherId: isExempt ? teacherId : null,
          grantedAt: isExempt ? new Date() : null,
        },
      },
    },
    { new: true, upsert: true }
  ).lean();

  return res.json({
    message: "Phone exemption updated successfully.",
    phoneExemption: profile.phoneExemption,
  });
}

module.exports = {
  listTeacherStudents,
  getTeacherStudentAttempts,
  getTeacherStudentAttemptDetail,
  setStudentPhoneExemption,
};
