import { useEffect, useState } from 'react';

const getCanHover = () =>
  typeof window !== 'undefined' &&
  window.innerWidth >= 1024 &&
  window.matchMedia('(hover: hover) and (pointer: fine)').matches;

const useCanHover = () => {
  const [canHover, setCanHover] = useState(getCanHover);

  useEffect(() => {
    const mediaQuery = window.matchMedia('(hover: hover) and (pointer: fine)');
    const updateCanHover = () => {
      setCanHover(window.innerWidth >= 1024 && mediaQuery.matches);
    };

    updateCanHover();
    mediaQuery.addEventListener?.('change', updateCanHover);
    window.addEventListener('resize', updateCanHover);

    return () => {
      mediaQuery.removeEventListener?.('change', updateCanHover);
      window.removeEventListener('resize', updateCanHover);
    };
  }, []);

  return canHover;
};

export default useCanHover;