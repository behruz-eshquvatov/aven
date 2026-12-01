import { useEffect, useRef, useState } from "react";
import { Check, GraduationCap, Presentation } from "lucide-react";
import MagneticButton from "../ui/MagneticButton";
import { useLanguage } from "../../context/LanguageContext";
import { landingTranslations } from "../../data/translations";

const iconMap = {
  student: GraduationCap,
  teacher: Presentation,
};

const pricingPlans = [
  {
    audience: "Student subscription",
    description:
      "A calmer plan for learners who want disciplined IELTS improvement without random practice.",
    features: [
      "Skill-based Listening, Reading, and Writing practice",
      "Structured feedback with weak-pattern visibility",
      "Progress tracking, timing behavior, and retry history",
      "A desktop-first workflow built for serious preparation",
    ],
    icon: GraduationCap,
    price: "$0.99",
    priceNote: "per month",
  },
  {
    audience: "Teacher subscription",
    description:
      "A class support layer for teachers who need visibility, accountability, and faster review.",
    features: [
      "Student activity visibility across homework and retries",
      "Individual weakness tracking inside group teaching",
      "Faster checking for reading and listening performance",
      "Better evidence for planning, feedback, and follow-up tasks",
    ],
    icon: Presentation,
    price: "$2.99",
    priceNote: "per month",
  },
];

function PricingCard({ plan }) {
  const { t } = useLanguage();
  const cardRef = useRef(null);
  const leaveTimeoutRef = useRef(null);
  const [isActive, setIsActive] = useState(false);
  const Icon = iconMap[plan.id] || GraduationCap;

  useEffect(() => {
    if (window.innerWidth < 1024 || !window.matchMedia("(hover: hover)").matches) {
      return;
    }

    const updatePointerPosition = (event) => {
      if (!cardRef.current || !isActive) {
        return;
      }

      const rect = cardRef.current.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;

      cardRef.current.style.setProperty("--card-x", `${x}px`);
      cardRef.current.style.setProperty("--card-y", `${y}px`);
    };

    window.addEventListener("pointermove", updatePointerPosition, { passive: true });

    return () => {
      window.removeEventListener("pointermove", updatePointerPosition);
    };
  }, [isActive]);

  useEffect(() => {
    return () => {
      if (leaveTimeoutRef.current) {
        window.clearTimeout(leaveTimeoutRef.current);
      }
    };
  }, []);

  const handlePointerEnter = () => {
    if (window.innerWidth < 1024 || !window.matchMedia("(hover: hover)").matches) return;
    if (leaveTimeoutRef.current) {
      window.clearTimeout(leaveTimeoutRef.current);
    }

    setIsActive(true);
  };

  const handlePointerLeave = () => {
    if (window.innerWidth < 1024 || !window.matchMedia("(hover: hover)").matches) return;
    if (leaveTimeoutRef.current) {
      window.clearTimeout(leaveTimeoutRef.current);
    }

    leaveTimeoutRef.current = window.setTimeout(() => {
      setIsActive(false);
    }, 220);
  };

  return (
    <article
      ref={cardRef}
      className="group relative overflow-hidden bg-white/10 p-[1.5px] shadow-[0_35px_100px_-60px_rgba(0,0,0,1)] transition duration-300"
      onPointerEnter={handlePointerEnter}
      onPointerLeave={handlePointerLeave}
    >
      <div
        className={`pointer-events-none absolute inset-0 transition duration-300 ${
          isActive ? "opacity-100" : "opacity-0"
        }`}
        style={{
          backgroundImage:
            "radial-gradient(320px circle at var(--card-x, 50%) var(--card-y, 50%), rgba(16,185,129,1), transparent 42%), radial-gradient(620px circle at var(--card-x, 50%) var(--card-y, 50%), rgba(16,185,129,0.16), transparent 60%)",
        }}
      />

      <div className="relative flex h-full flex-col overflow-hidden bg-[#0b0b0b] p-5 sm:p-7">
        <div className="pointer-events-none absolute -right-10 -top-10 h-40 w-40 rounded-full bg-white/[0.04] blur-3xl" />
        <div
          className={`pointer-events-none absolute inset-0 transition duration-300 ${
            isActive ? "opacity-100" : "opacity-0"
          }`}
        >
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_var(--card-x,_50%)_var(--card-y,_50%),rgba(16,185,129,0.18),transparent_44%)]" />
        </div>

        <div className="relative flex h-full flex-col">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-4">
              <span
                className={`inline-flex h-12 w-12 items-center justify-center border bg-white/[0.06] text-white transition duration-300 ${
                  isActive
                    ? "border-emerald-300/20 bg-white/[0.08]"
                    : "border-white/10"
                }`}
              >
                <Icon className="h-5 w-5" />
              </span>
              <div>
                <p className="text-[0.72rem] font-semibold uppercase tracking-[0.22em] text-white/42">
                  {t(plan.audience)}
                </p>
                <div className="mt-3 sm:mt-4 flex items-end gap-3">
                  <span className="text-4xl sm:text-5xl font-semibold tracking-[-0.08em] text-white">
                    {plan.price}
                  </span>
                  <span className="pb-1.5 sm:pb-2 text-sm text-white/52">
                    {t(landingTranslations.pricing.perMonth)}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <p className="mt-5 sm:mt-6 max-w-xl text-[0.95rem] sm:text-[1.02rem] leading-7 sm:leading-8 text-white/68">
            {t(plan.description)}
          </p>

          <div className="mt-6 sm:mt-8 space-y-3 sm:space-y-4 border-t border-white/8 pt-5 sm:pt-6">
            {plan.features.map((feature, idx) => (
              <div className="flex items-start gap-3" key={idx}>
                <span
                  className={`mt-1 inline-flex h-5 w-5 sm:h-6 sm:w-6 flex-none items-center justify-center border bg-white/[0.05] text-emerald-300 transition duration-300 ${
                    isActive
                      ? "border-emerald-300/20 bg-emerald-500/10"
                      : "border-white/10"
                  }`}
                >
                  <Check className="h-3 w-3 sm:h-3.5 sm:w-3.5" />
                </span>
                <p className="text-[0.92rem] sm:text-[0.98rem] leading-6 sm:leading-7 text-white/72">
                  {t(feature)}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </article>
  );
}

function FinalCtaSection() {
  const { t } = useLanguage();

  return (
    <section className="relative overflow-hidden bg-[#050505] section-space" id="pricing">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute inset-x-0 top-0 h-32 bg-gradient-to-b from-white/[0.05] to-transparent" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,rgba(255,255,255,0.035)_1px,transparent_1px),linear-gradient(to_bottom,rgba(255,255,255,0.025)_1px,transparent_1px)] bg-[size:34px_34px]" />
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(255,255,255,0.08),transparent_38%),radial-gradient(circle_at_bottom,rgba(16,185,129,0.06),transparent_30%)]" />
      </div>

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-4xl text-center">
          <div className="mx-auto w-fit space-y-3">
            <span className="mx-auto block h-px w-20 bg-white/75" />
            <p className="text-sm font-semibold tracking-[-0.03em] text-white/62">
              {t(landingTranslations.pricing.sectionTag)}
            </p>
          </div>
          <h2 className="mt-4 text-3xl font-semibold leading-[1.05] tracking-[-0.06em] text-white sm:text-5xl lg:text-7xl lg:leading-[0.96] lg:tracking-[-0.08em]">
            {t(landingTranslations.pricing.heading.part1)}
            <span className="font-light italic">
              {t(landingTranslations.pricing.heading.work)}
            </span>
            {t(landingTranslations.pricing.heading.part2)}
          </h2>
          <p className="mx-auto mt-4 sm:mt-6 max-w-3xl text-[0.95rem] leading-7 text-white/66 sm:text-[1.08rem] sm:leading-8 md:text-[1.14rem]">
            {t(landingTranslations.pricing.intro)}
          </p>
        </div>

        <div className="mt-8 sm:mt-14 grid gap-4 lg:grid-cols-2">
          {landingTranslations.pricing.plans.map((plan) => (
            <PricingCard key={plan.id} plan={plan} />
          ))}
        </div>

        <div className="mt-8 sm:mt-10 flex flex-col items-center gap-4 text-center">
          <p className="max-w-2xl text-xs sm:text-sm leading-6 sm:leading-7 text-white/48">
            {t(landingTranslations.pricing.disclaimer)}
          </p>
          <div className="flex items-center justify-center">
            <MagneticButton
              hoverLabel={t(landingTranslations.pricing.beginNow)}
              innerClassName="emerald-gradient-fill group relative inline-flex items-center justify-center overflow-hidden rounded-full border border-emerald-300/20 px-6 py-3.5 sm:px-8 sm:py-4 text-xs sm:text-sm font-black uppercase tracking-[0.14em] text-white shadow-[0_22px_60px_-28px_rgba(16,185,129,0.72)]"
              to="/student/auth"
            >
              <div className="absolute inset-0 flex h-full w-full justify-center [transform:skew(-12deg)_translateX(-150%)] group-hover:duration-1000 group-hover:[transform:skew(-12deg)_translateX(150%)]">
                <div className="h-full w-8 bg-white/35 blur-sm" />
              </div>
              <span className="relative">
                {t(landingTranslations.pricing.startFreeTrial)}
              </span>
            </MagneticButton>
          </div>
        </div>
      </div>
    </section>
  );
}

export default FinalCtaSection;
