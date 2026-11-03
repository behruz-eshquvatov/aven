import { motion } from "framer-motion";

export default function AnimatedBurger({ isOpen = false, className = "" }) {
  const lineTransition = {
    type: "spring",
    stiffness: 380,
    damping: 28,
  };

  return (
    <span className={`relative flex h-5 w-5 flex-col items-center justify-center ${className}`}>
      <motion.span
        animate={
          isOpen
            ? { y: 0, rotate: 45, width: "18px" }
            : { y: -5, rotate: 0, width: "18px" }
        }
        className="absolute h-[2px] rounded-full bg-slate-900"
        initial={false}
        transition={lineTransition}
      />
      <motion.span
        animate={
          isOpen
            ? { opacity: 0, scaleX: 0 }
            : { opacity: 1, scaleX: 1, width: "14px" }
        }
        className="absolute h-[2px] origin-left self-start ml-[1px] rounded-full bg-slate-900"
        initial={false}
        transition={{ duration: 0.15, ease: "easeInOut" }}
      />
      <motion.span
        animate={
          isOpen
            ? { y: 0, rotate: -45, width: "18px" }
            : { y: 5, rotate: 0, width: "18px" }
        }
        className="absolute h-[2px] rounded-full bg-slate-900"
        initial={false}
        transition={lineTransition}
      />
    </span>
  );
}

