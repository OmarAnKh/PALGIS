// cn(): join CSS class names, and let a later Tailwind class win over an earlier one
// (e.g. cn('px-2', big && 'px-4') gives 'px-4'). Used by every component in components/ui.
import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
