import { motion } from 'framer-motion'

export function LogoMark({ size = 26 }: { size?: number }) {
  return (
    <motion.svg whileHover={{ rotate: 6, scale: 1.06 }} transition={{ type:'spring', stiffness:320, damping:16 }} width={size} height={size} viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
      <motion.path d="M4 22H11L17 7H24" stroke="var(--accent)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" initial={{pathLength:0,opacity:0}} animate={{pathLength:1,opacity:1}} transition={{duration:.7}} />
      <motion.path d="M4 6V22H24" stroke="var(--accent-2)" strokeWidth="1" opacity=".48" initial={{pathLength:0}} animate={{pathLength:1}} transition={{duration:.5,delay:.25}} />
      <motion.circle cx="14" cy="14.5" r="2.8" fill="var(--surface-1)" stroke="var(--accent-2)" strokeWidth="1.5" initial={{scale:0}} animate={{scale:1}} transition={{type:'spring',delay:.55}} />
    </motion.svg>
  )
}
