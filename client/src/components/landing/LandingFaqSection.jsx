import { faqItems } from "../../data/siteContent";
import FaqAccordion from "../ui/FaqAccordion";

function LandingFaqSection() {
  return (
    <section className="section-space" id="faq">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="space-y-8 sm:space-y-12">
          <div className="mx-auto max-w-4xl text-center">
            <div className="mx-auto w-fit space-y-3">
              <span className="mx-auto block h-px w-20 sm:w-28 bg-slate-900" />
              <p className="text-sm font-semibold tracking-[-0.03em] text-slate-950">
                Frequently Asked Questions
              </p>
            </div>

            <h2 className="mt-4 text-3xl font-semibold leading-[1.05] tracking-[-0.06em] text-slate-950 sm:text-5xl lg:text-7xl lg:leading-[0.96] lg:tracking-[-0.08em]">
              Clear answers before you commit to a more{" "}
              <span className="font-light italic">structured</span> way of preparing.
            </h2>
          </div>

          <div className="mx-auto max-w-4xl">
            <FaqAccordion className="w-full border-t border-slate-200/85 pt-3 sm:pt-5" includeAiRow items={faqItems} />
          </div>
        </div>
      </div>
    </section>
  );
}

export default LandingFaqSection;
