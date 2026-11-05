import { useState, useEffect } from "react";
import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { ChevronRight } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { brand, headerNav } from "../../data/siteContent";
import { useHeaderVisibility } from "../../hooks/useHeaderVisibility";
import { scrollToSection } from "../../lib/scroll";
import MagneticButton from "../ui/MagneticButton";
import BrandLogo from "../ui/BrandLogo";
import LanguageSelector from "../ui/LanguageSelector";
import { useLanguage } from "../../context/LanguageContext";
import { landingTranslations } from "../../data/translations";

const headerVariants = {
  initial: {
    y: -20,
    opacity: 0,
  },
  visible: (custom) => ({
    y: 0,
    opacity: 1,
    backgroundColor: custom.isMobileMenuOpen
      ? "#ffffff"
      : custom.isCompact
        ? "rgba(255, 255, 255, 0.82)"
        : "rgba(255, 255, 255, 0)",
    backdropFilter: custom.isMobileMenuOpen
      ? "none"
      : custom.isCompact
        ? "blur(16px)"
        : "blur(0px)",
    borderBottomColor: custom.isMobileMenuOpen
      ? "#f1f5f9"
      : custom.isCompact
        ? "#cbd5e1"
        : "rgba(255, 255, 255, 0)",
    paddingTop: custom.isCompact ? "14px" : "20px",
    paddingBottom: custom.isCompact ? "14px" : "20px",
    transition: {
      type: "spring",
      stiffness: 260,
      damping: 30,
    },
  }),
};

const logoVariants = {
  compact: { scale: 0.94, transition: { type: "spring", stiffness: 300 } },
  expanded: { scale: 1, transition: { type: "spring", stiffness: 300 } },
};

const mobileMenuVariants = {
  closed: {
    opacity: 0,
    transition: {
      duration: 0.2,
      ease: "easeInOut",
    },
  },
  open: {
    opacity: 1,
    transition: {
      duration: 0.25,
      ease: "easeOut",
      staggerChildren: 0.04,
      delayChildren: 0.05,
    },
  },
};

const mobileItemVariants = {
  closed: { opacity: 0, y: 10 },
  open: {
    opacity: 1,
    y: 0,
    transition: {
      type: "spring",
      stiffness: 350,
      damping: 30,
    },
  },
};

const MotionHeader = motion.header;
const MotionDiv = motion.div;

const landingSectionMap = {
  Home: "top",
  "How It Works": "how-it-works",
  "For Students": "students",
  "For Teachers": "teachers",
  Pricing: "pricing",
  FAQ: "faq",
};

function RollingLabel({ label, active = false }) {
  return (
    <span className="relative block h-[1.2rem] overflow-hidden">
      <span
        className={`flex flex-col transition-transform duration-300 ease-out group-hover/header-link:-translate-y-1/2 ${active ? "-translate-y-1/2" : "translate-y-0"
          }`}
      >
        <span className="h-[1.2rem]">{label}</span>
        <span className="h-[1.2rem] text-slate-950">{label}</span>
      </span>
    </span>
  );
}

import AnimatedBurger from "../ui/AnimatedBurger";

function buildNavItems() {
  return headerNav.map((item) => {
    const sectionId = landingSectionMap[item.label];

    if (sectionId) {
      return {
        ...item,
        sectionId,
        to: sectionId === "top" ? "/" : `/#${sectionId}`,
      };
    }

    return item;
  });
}

function resolveActiveTarget(location) {
  if (location.pathname === "/" && location.hash) {
    return `/${location.hash}`;
  }
  return location.pathname;
}

function Header() {
  const { isCompact } = useHeaderVisibility();
  const { t } = useLanguage();
  const location = useLocation();
  const navigate = useNavigate();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const isLandingPage = location.pathname === "/";
  const activeTarget = resolveActiveTarget(location);

  const navKeyMap = {
    Home: "home",
    "How It Works": "howItWorks",
    "For Students": "forStudents",
    "For Teachers": "forTeachers",
    Pricing: "pricing",
    FAQ: "faq",
  };

  const navItems = buildNavItems().map((item) => {
    const key = navKeyMap[item.label];
    const localizedLabel = key ? t(landingTranslations.header.nav[key]) : item.label;
    return {
      ...item,
      label: localizedLabel,
    };
  });

  // Close menu on route or anchor hash change
  useEffect(() => {
    setIsMobileMenuOpen(false);
  }, [location.pathname, location.hash]);

  // Lock body scroll whenever mobile menu is open
  useEffect(() => {
    if (isMobileMenuOpen) {
      const originalOverflow = document.body.style.overflow;
      const originalTouchAction = document.body.style.touchAction;
      document.body.style.overflow = "hidden";
      document.body.style.touchAction = "none";

      return () => {
        document.body.style.overflow = originalOverflow;
        document.body.style.touchAction = originalTouchAction;
      };
    }
  }, [isMobileMenuOpen]);

  // Close menu on Escape key press
  useEffect(() => {
    if (!isMobileMenuOpen) return;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setIsMobileMenuOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileMenuOpen]);

  const handleSectionClick = (event, item) => {
    setIsMobileMenuOpen(false);
    if (!item.sectionId) return;
    if (!isLandingPage) return;

    event.preventDefault();

    if (item.sectionId === "top") {
      navigate("/");
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }

    navigate(`/#${item.sectionId}`);
    scrollToSection(item.sectionId);
  };

  return (
    <>
      <MotionHeader
        animate="visible"
        className="fixed inset-x-0 top-0 z-50 transition-colors"
        custom={{ isCompact, isMobileMenuOpen }}
        initial="initial"
        style={{ borderBottomWidth: 1, borderBottomStyle: "solid" }}
        variants={headerVariants}
      >
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 sm:px-6 lg:px-8">
          <Link
            className="group flex shrink-0 items-center gap-3 text-slate-900"
            onClick={(event) => {
              setIsMobileMenuOpen(false);
              if (!isLandingPage) return;

              event.preventDefault();
              navigate("/");
              scrollToSection("top");
            }}
            to="/"
          >
            <MotionDiv
              animate={isCompact ? "compact" : "expanded"}
              className="flex items-center"
              variants={logoVariants}
            >
              {/* Made logo slightly smaller on mobile (h-[22px] vs sm:h-8) */}
              <BrandLogo className="h-[22px] w-auto sm:h-8" />
            </MotionDiv>
          </Link>

          <LayoutGroup>
            <nav className="hidden items-center gap-1 lg:flex">
              {navItems.map((item) => {
                const isActive = activeTarget === item.to;

                return (
                  <Link
                    className={`group/header-link relative rounded-full px-4 py-2 text-sm font-medium transition-colors ${isActive ? "text-slate-950" : "text-slate-600 hover:text-slate-950"
                      }`}
                    key={item.label}
                    onClick={
                      item.sectionId
                        ? (event) => handleSectionClick(event, item)
                        : undefined
                    }
                    to={item.to}
                  >
                    <RollingLabel active={isActive} label={item.label} />

                    {isActive && (
                      <MotionDiv
                        className="absolute inset-x-3 bottom-0 h-px rounded-full bg-slate-950"
                        initial={false}
                        layoutId="header-active-line"
                        transition={{
                          type: "spring",
                          bounce: 0.2,
                          duration: 0.5,
                        }}
                      />
                    )}
                  </Link>
                );
              })}
            </nav>
          </LayoutGroup>

          <div className="hidden lg:flex items-center gap-3">
            <LanguageSelector tone="glass" />
            <MagneticButton
              className="rounded-full"
              innerClassName="emerald-gradient-fill group relative inline-flex items-center justify-center overflow-hidden rounded-full border border-emerald-300/30 px-5 py-3 text-sm font-semibold text-white shadow-[0_18px_45px_-28px_rgba(16,185,129,0.72)]"
              to="/student/auth"
            >
              <div className="absolute inset-0 flex h-full w-full justify-center [transform:skew(-12deg)_translateX(-150%)] group-hover:duration-1000 group-hover:[transform:skew(-12deg)_translateX(150%)]">
                <div className="h-full w-8 bg-white/40 blur-sm" />
              </div>
              <span className="relative inline-flex items-center gap-3">
                <RollingLabel label={t(landingTranslations.header.getStarted)} />
                <ChevronRight className="h-4 w-4 text-white" />
              </span>
            </MagneticButton>
          </div>

          {/* Minimalist animated burger toggle */}
          <div className="flex items-center gap-2 lg:hidden">
            <LanguageSelector tone="glass" />
            <button
              aria-expanded={isMobileMenuOpen}
              aria-label={isMobileMenuOpen ? "Close menu" : "Open menu"}
              className="relative inline-flex h-10 w-10 items-center justify-center rounded-full text-slate-900 transition-colors hover:bg-slate-100 active:scale-95"
              onClick={() => setIsMobileMenuOpen((prev) => !prev)}
              type="button"
            >
              <AnimatedBurger align="right" isOpen={isMobileMenuOpen} />
            </button>
          </div>
        </div>
      </MotionHeader>

      {/* Full-width, solid opaque mobile takeover menu */}
      <AnimatePresence>
        {isMobileMenuOpen && (
          <motion.div
            animate="open"
            className="fixed inset-0 z-40 flex h-[100dvh] w-full flex-col justify-between bg-white px-6 pb-8 pt-20 shadow-none lg:hidden"
            exit="closed"
            initial="closed"
            variants={mobileMenuVariants}
          >
            {/* Top / middle: Minimalist list of navigation items */}
            <div className="flex flex-1 flex-col justify-start overflow-y-auto pt-6">
              <LayoutGroup id="mobile-fullscreen-nav">
                <nav className="flex flex-col space-y-2">
                  {navItems.map((item) => {
                    const isActive = activeTarget === item.to;

                    return (
                      <motion.div key={item.label} variants={mobileItemVariants}>
                        <Link
                          className={`flex items-center justify-between rounded-xl px-2 py-3 text-lg tracking-tight transition-colors ${isActive
                              ? "font-semibold text-slate-950"
                              : "font-medium text-slate-600 hover:text-slate-950"
                            }`}
                          onClick={
                            item.sectionId
                              ? (event) => handleSectionClick(event, item)
                              : () => setIsMobileMenuOpen(false)
                          }
                          to={item.to}
                        >
                          <span>{item.label}</span>
                          {isActive && (
                            <motion.span
                              className="h-2 w-2 rounded-full bg-emerald-500"
                              layoutId="mobile-fullscreen-dot"
                              transition={{
                                type: "spring",
                                stiffness: 380,
                                damping: 28,
                              }}
                            />
                          )}
                        </Link>
                      </motion.div>
                    );
                  })}
                </nav>
              </LayoutGroup>
            </div>

            {/* Bottom: Docked full-width Get Started button */}
            <motion.div
              className="mt-auto pt-4"
              variants={mobileItemVariants}
            >
              <Link
                className="emerald-gradient-fill flex w-full items-center justify-center gap-2 rounded-2xl py-3.5 text-base font-semibold text-white shadow-[0_14px_30px_-10px_rgba(16,185,129,0.5)] transition-transform active:scale-[0.99]"
                onClick={() => setIsMobileMenuOpen(false)}
                to="/student/auth"
              >
                <span>{t(landingTranslations.header.getStarted)}</span>
                <ChevronRight className="h-4 w-4 text-white" />
              </Link>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}

export default Header;