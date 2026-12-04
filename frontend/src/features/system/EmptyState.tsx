// A centred message with an icon, a short explanation and (optionally) one button.
// Used for "nothing here yet" and "could not load" screens.
import type { ComponentType, ReactNode } from 'react'
import { cn } from '@/lib/utils'

interface Props {
  icon: ComponentType<{ className?: string }>
  title: string
  children?: ReactNode     // explanation
  action?: ReactNode       // e.g. a <Button>
  tone?: 'default' | 'error'
  className?: string
}

export default function EmptyState({ icon: Icon, title, children, action, tone = 'default', className }: Props) {
  return (
    <div className={cn('mx-auto flex max-w-md flex-col items-center gap-3 px-6 py-12 text-center', className)}
         role={tone === 'error' ? 'alert' : undefined}>
      <span className={cn('grid size-12 place-items-center rounded-full',
                          tone === 'error' ? 'bg-destructive/10 text-destructive' : 'bg-accent text-primary')}>
        <Icon className="size-6" aria-hidden />
      </span>
      <h2 className="text-lg font-semibold">{title}</h2>
      {children && <div className="text-sm leading-relaxed text-muted-foreground">{children}</div>}
      {action}
    </div>
  )
}
