// Which page is open, kept in the address bar after "#": #/ (assistant), #/report, #/documents.
// Using the hash means the browser's Back button works and a page can be opened from a link,
// without a router library and without any change to the backend.
import { useEffect, useState } from 'react'

export type Page = 'assistant' | 'associations' | 'report' | 'documents'
export const PAGES: Page[] = ['assistant', 'associations', 'report', 'documents']

function pageFromHash(): Page {
  const name = window.location.hash.replace(/^#\/?/, '')
  return (PAGES as string[]).includes(name) ? (name as Page) : 'assistant'
}

/** The link to a page, e.g. "#/report". */
export function pageHref(page: Page): string {
  return page === 'assistant' ? '#/' : `#/${page}`
}

export function useHashPage(): [Page, (page: Page) => void] {
  const [page, setPage] = useState<Page>(pageFromHash)

  useEffect(() => {
    const onHashChange = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  function goTo(next: Page) {
    window.location.hash = pageHref(next) // fires "hashchange", which updates `page`
  }
  return [page, goTo]
}
