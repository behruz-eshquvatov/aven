import FaqAccordion from "../ui/FaqAccordion";
import { useLanguage } from "../../context/LanguageContext";
import { landingTranslations } from "../../data/translations";

function LandingFaqSection() {
  const { t } = useLanguage();

  return (
    <section className="section-space" id="faq">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="space-y-8 sm:space-y-12">
          <div className="mx-auto max-w-4xl text-center">
            <div className="mx-auto w-fit space-y-3">
              <span className="mx-auto block h-px w-20 sm:w-28 bg-slate-900" />
              <p className="text-sm font-semibold tracking-[-0.03em] text-slate-950">
                {t(landingTranslations.faq.sectionTag)}
              </p>
            </div>

            <h2 className="mt-4 text-3xl font-semibold leading-[1.05] tracking-[-0.06em] text-slate-950 sm:text-5xl lg:text-7xl lg:leading-[0.96] lg:tracking-[-0.08em]">
              {t(landingTranslations.faq.heading.part1)}
              <span className="font-light italic">
                {t(landingTranslations.faq.heading.structured)}
              </span>
              {t(landingTranslations.faq.heading.part2)}
            </h2>
          </div>

          <div className="mx-auto max-w-4xl">
            <FaqAccordion
              className="w-full border-t border-slate-200/85 pt-3 sm:pt-5"
              includeAiRow
              items={landingTranslations.faq.items}
            />
          </div>
        </div>
      </div>
    </section>
  );
}

export default LandingFaqSection;
