import type { CSSProperties, ElementType, ReactNode } from 'react'
import { useInView } from './motion'

/** Fades and lifts its children into place on first view. Under reduced motion it renders in place. */
export function Reveal({ children, delay = 0, as: Tag = 'div', className, style }: {
  children: ReactNode; delay?: number; as?: ElementType; className?: string; style?: CSSProperties
}) {
  const [ref, seen] = useInView<HTMLElement>()
  return (
    <Tag ref={ref} className={`reveal ${seen ? 'is-shown' : ''} ${className ?? ''}`} style={{ ...style, '--reveal-delay': `${delay}ms` } as CSSProperties}>
      {children}
    </Tag>
  )
}
