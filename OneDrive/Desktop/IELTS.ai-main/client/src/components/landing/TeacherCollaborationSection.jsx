import { motion } from "framer-motion";
import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import MagneticButton from "../ui/MagneticButton";
import { useLanguage } from "../../context/LanguageContext";
import { landingTranslations } from "../../data/translations";

const teacherEvidenceRows = [
  {
    id: "01",
    title: "Homework accountability",
    copy:
      "Tasks are completed inside a controlled environment with restricted answer visibility, playback rules, repeated-attempt conditions, and behavior tracking. Teachers can review not only the score, but also the honesty and effort behind it.",
  },
  {
    id: "02",
    title: "Individual diagnosis in group classes",
    copy:
      "Instead of showing only a final result, the platform breaks errors down by section, task type, and repeated pattern. This helps teachers see whether a student is really blocked by Part 3 listening, map questions, multiple choice, or another specific weakness.",
  },
  {
    id: "03",
    title: "Faster checking and feedback",
    copy:
      "Listening and reading tasks can be evaluated immediately, while writing receives structured analysis on grammar, vocabulary, coherence, and task response. Lesson time shifts away from repetitive checking and toward actual teaching decisions.",
  },
  {
    id: "04",
    title: "Realistic planning and motivation",
    copy:
      "Teachers gain visibility into workload, consistency, and progress over time. That makes it easier to challenge unrealistic score timelines, reinforce disciplined study behavior, and guide students toward plans they can actually sustain.",
  },
];

const teacherIntroImages = [
  {
    alt: "Teacher collaborating with students around a laptop",
    src: "https://images.unsplash.com/photo-1522202176988-66273c2fd55f?auto=format&fit=crop&w=1400&q=80",
  },
  {
    alt: "Students working with laptops in a study setting",
    src: "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1400&q=80",
  },
];

const fadeUpVariants = {
  initial: { opacity: 0, y: 20 },
  animate: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.55, ease: [0.22, 1, 0.36, 1] },
  },
};

const teacherCardVariants = {
  initial: { opacity: 0, y: 26 },
  animate: (index) => ({
    opacity: 1,
    y: 0,
    transition: {
      delay: 0.12 + index * 0.08,
      duration: 0.55,
      ease: [0.22, 1, 0.36, 1],
    },
  }),
};

const SOLUTION_HANDLE_HEIGHT = "4.75rem";

function TeacherEvidenceCard({ row, isOpen, onToggle }) {
  const { t } = useLanguage();
  const [isHovered, setIsHovered] = useState(false);
  const cardRef = useRef(null);

  useEffect(() => {
    if (window.innerWidth < 1024 || !window.matchMedia("(hover: hover)").matches) {
      return;
    }

    const handlePointerMove = (event) => {
      if (!cardRef.current) {
        return;
      }

      const rect = cardRef.current.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;

      cardRef.current.style.setProperty("--card-x", `${x}px`);
      cardRef.current.style.setProperty("--card-y", `${y}px`);
    };

    window.addEventListener("pointermove", handlePointerMove, { passive: true });

    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
    };
  }, []);

  const isDesktop = typeof window !== "undefined" && window.innerWidth >= 1024;
  const isResponseVisible = isDesktop ? isHovered : isOpen;

  return (
    <article
      ref={cardRef}
      className="group/teacher-card relative min-h-[24rem] sm:min-h-[26rem] lg:min-h-[29rem] overflow-visible bg-slate-200 p-[1.5px] transition-colors duration-600 backdrop-blur-xl"
      onMouseLeave={() => isDesktop && setIsHovered(false)}
      style={
        isDesktop
          ? {
              backgroundImage:
                "radial-gradient(480px circle at var(--card-x, 50%) var(--card-y, 50%), rgba(16,185,129,1), transparent 68%), radial-gradient(760px circle at var(--card-x, 50%) var(--card-y, 50%), rgba(16,185,129,0.14), transparent 62%)",
            }
          : undefined
      }
    >
      <div className="relative flex h-full min-h-[24rem] sm:min-h-[26rem] lg:min-h-[29rem] flex-col overflow-hidden bg-[#faf7f2] p-5 sm:p-7">
        <div className="pointer-events-none absolute -right-5 -bottom-10 text-[10rem] sm:text-[14rem] lg:text-[17rem] font-black leading-none tracking-[-0.08em] text-slate-900/5 opacity-100 lg:opacity-0 transition-opacity duration-500 group-hover/teacher-card:opacity-100">
          {row.id}
        </div>

        <div
          className={`relative z-10 pr-6 sm:pr-10 transition-all ${isResponseVisible
              ? "-translate-y-14 opacity-0 duration-300 ease-out"
              : "translate-y-0 opacity-100 duration-500 ease-out"
            }`}
        >
          <span className="block text-[0.68rem] font-semibold uppercase tracking-[0.22em] text-slate-400">
            {t(landingTranslations.teachers.teacherFocusLabel)}
          </span>
          <h3 className="mt-4 sm:mt-5 text-[1.15rem] sm:text-[1.3rem] lg:text-[1.42rem] font-semibold leading-tight tracking-[-0.04em] text-slate-950">
            {t(row.title)}
          </h3>
        </div>

        <div
          className={`absolute inset-x-0 bottom-0 z-20 transition-transform duration-400 ${isResponseVisible ? "translate-y-0" : "translate-y-[calc(100%-3.6rem)] sm:translate-y-[calc(100%-4.75rem)]"
            }`}
          tabIndex={-1}
        >
          <button
            className="flex w-full items-center bg-transparent bg-linear-to-b from-transparent to-[#faf7f2] px-3 py-1 sm:py-2 text-left"
            onClick={onToggle}
            type="button"
          >
            <span
              onBlur={() => isDesktop && setIsHovered(false)}
              onFocus={() => isDesktop && setIsHovered(true)}
              onMouseEnter={() => isDesktop && setIsHovered(true)}
              className="group/teacher-solution inline-flex w-fit cursor-pointer items-center gap-2 p-3 sm:p-4 text-sm font-semibold text-slate-950 transition duration-300 group-hover/teacher-card:text-slate-700 group-hover/teacher-solution:scale-[1.03] group-hover/teacher-solution:text-slate-700"
            >
              <span>{t(landingTranslations.teachers.platformResponseLabel)}</span>
              <ArrowUpRight className="h-4 w-4 transition-transform duration-500 group-hover/teacher-solution:translate-x-0.5 group-hover/teacher-solution:-translate-y-0.5 group-hover/teacher-solution:scale-110" />
            </span>
          </button>

          <div
            className={`h-[24rem] sm:h-[26rem] lg:h-[29rem] px-5 sm:px-7 pb-7 pt-4 sm:pt-6 transition-colors duration-400 ${isResponseVisible ? "bg-[#faf7f2]" : "bg-transparent"
              }`}
          >
            <span className="block text-[0.68rem] font-semibold uppercase tracking-[0.22em] text-slate-400">
              {t(landingTranslations.teachers.responseLabel)}
            </span>
            <p className="mt-4 sm:mt-5 text-[0.98rem] sm:text-[1.1rem] lg:text-[1.16rem] font-medium leading-7 sm:leading-8 tracking-[-0.03em] text-slate-950">
              {t(row.copy)}
            </p>
          </div>
        </div>
      </div>
    </article>
  );
}

function TeacherCollaborationSection() {
  const { t } = useLanguage();
  const [openCardId, setOpenCardId] = useState(null);

  const handleToggle = (id) => {
    setOpenCardId((current) => (current === id ? null : id));
  };

  return (
    <section className="relative bg-[#f1ede6] section-space" id="teacher-collaboration">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="space-y-8 sm:space-y-14">
          <div className="relative space-y-3 lg:pt-3">
            <motion.div
              animate="animate"
              className="w-fit space-y-3 lg:absolute lg:left-0 lg:top-6"
              initial="initial"
              variants={fadeUpVariants}
            >
              <span className="block h-px w-20 sm:w-28 lg:w-full bg-slate-900" />
              <p className="text-sm font-semibold tracking-[-0.03em] text-slate-950">
                {t(landingTranslations.teachers.sectionTag)}
              </p>
            </motion.div>

            <motion.h2
              animate="animate"
              className="text-3xl font-semibold leading-[1.05] tracking-[-0.06em] text-slate-950 sm:text-5xl lg:text-7xl lg:leading-[0.96] lg:tracking-[-0.08em] lg:[text-indent:15rem]"
              initial="initial"
              variants={fadeUpVariants}
            >
              {t(landingTranslations.teachers.heading.part1)}
              <span className="font-light italic">
                {t(landingTranslations.teachers.heading.evidence)}
              </span>
              {t(landingTranslations.teachers.heading.part2)}
            </motion.h2>

            <div className="mt-6 sm:mt-8 grid gap-6 sm:gap-8 xl:grid-cols-2">
              <motion.div
                animate="animate"
                className="space-y-3 sm:space-y-4 text-[0.98rem] sm:text-[1.08rem] leading-7 sm:leading-8 text-slate-700"
                initial="initial"
                variants={fadeUpVariants}
              >
                <img
                  alt={teacherIntroImages[0].alt}
                  className="h-[180px] sm:h-[220px] lg:h-[250px] w-full object-cover"
                  src={teacherIntroImages[0].src}
                />
                <span className="block">
                  {t(landingTranslations.teachers.introP1)}
                </span>
              </motion.div>
              <motion.div
                animate="animate"
                className="space-y-3 sm:space-y-4 text-[0.98rem] sm:text-[1.08rem] leading-7 sm:leading-8 text-slate-700"
                initial="initial"
                variants={fadeUpVariants}
              >
                <img
                  alt={teacherIntroImages[1].alt}
                  className="h-[180px] sm:h-[220px] lg:h-[250px] w-full object-cover"
                  src={teacherIntroImages[1].src}
                />
                <span className="block">
                  {t(landingTranslations.teachers.introP2)}
                </span>
              </motion.div>
            </div>
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            {landingTranslations.teachers.cards.map((row, index) => (
              <motion.div
                animate="animate"
                custom={index}
                initial="initial"
                key={row.id}
                variants={teacherCardVariants}
              >
                <TeacherEvidenceCard
                  isOpen={openCardId === row.id}
                  onToggle={() => handleToggle(row.id)}
                  row={row}
                />
              </motion.div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

export default TeacherCollaborationSection;
