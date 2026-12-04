// Toasts (short messages in a corner: "area changed", "CSV downloaded"). Based on shadcn/ui's
// sonner.tsx, without the next-themes package. Show one with:  toast.success(t('areaChanged'))
import { Toaster as Sonner, type ToasterProps } from 'sonner'

function Toaster(props: ToasterProps) {
  return (
    <Sonner
      className="toaster group"
      style={
        {
          '--normal-bg': 'var(--popover)',
          '--normal-text': 'var(--popover-foreground)',
          '--normal-border': 'var(--border)',
          fontFamily: 'var(--font-sans)',
        } as React.CSSProperties
      }
      {...props}
    />
  )
}

export { Toaster }
