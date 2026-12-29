import { ChevronLeft, ChevronRight, Search, X } from "lucide-react";
import { useState, type ReactNode } from "react";
export function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <section className={"panel " + className}>{children}</section>;
}
export function useList<T>(items: T[], label: (item: T) => string, size = 6) {
  const [page, setPage] = useState(1),
    [query, setQuery] = useState("");
  // Keep the current matches while an inventory name is being edited.
  const [labels, setLabels] = useState<string[]>([]);
  const list = items
    .map((item, index) => ({ item, index }))
    .filter(({ item, index }) =>
      (labels[index] ?? label(item))
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
    );
  const total = list.length,
    pages = Math.max(1, Math.ceil(total / size)),
    current = Math.min(page, pages);
  const start = (current - 1) * size;
  return {
    rows: list.slice(start, start + size),
    page: current,
    pages,
    total,
    start,
    size,
    setPage,
    query,
    removeIndex: (index: number) =>
      setLabels((old) => old.filter((_, i) => i !== index)),
    search: (value: string) => {
      setLabels(value ? items.map(label) : []);
      setQuery(value);
      setPage(1);
    },
  };
}
type List = ReturnType<typeof useList>;
export function Filter({ list, label }: { list: List; label: string }) {
  return (
    <div className="filter">
      <Search size={18} />
      <input
        type="search"
        value={list.query}
        onChange={(e) => list.search(e.target.value)}
        aria-label={label}
        placeholder={label}
      />
      {list.query && (
        <button aria-label="Clear search" onClick={() => list.search("")}>
          <X size={17} />
        </button>
      )}
    </div>
  );
}
export function Pagination({ list, label }: { list: List; label: string }) {
  const { total, start, page, pages, setPage, size } = list;
  if (!total) return <p className="empty">No matching items</p>;
  if (pages === 1) return null;
  return (
    <nav className="pager" aria-label={label}>
      <span role="status">
        {start + 1}–{Math.min(total, start + size)} of {total}
      </span>
      <button
        aria-label="Previous page"
        disabled={page === 1}
        onClick={() => setPage(page - 1)}
      >
        <ChevronLeft size={17} />
      </button>
      {Array.from(
        { length: Math.min(3, pages) },
        (_, i) => i + Math.max(1, Math.min(page - 1, pages - 2)),
      ).map((n) => (
        <button
          aria-label={"Page " + n}
          aria-current={page === n ? "page" : undefined}
          key={n}
          onClick={() => setPage(n)}
        >
          {n}
        </button>
      ))}
      <button
        aria-label="Next page"
        disabled={page === pages}
        onClick={() => setPage(page + 1)}
      >
        <ChevronRight size={17} />
      </button>
    </nav>
  );
}
