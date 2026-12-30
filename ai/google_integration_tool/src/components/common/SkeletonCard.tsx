/**
 * 統一骨架屏載入動畫元件（Skeleton）。
 */
interface SkeletonCardProps {
  rows?: number;
}

export function SkeletonCard({ rows = 4 }: SkeletonCardProps) {
  return (
    <div className="space-y-3 py-2 animate-pulse" aria-label="載入中">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="rounded-lg border border-gray-200/70 dark:border-[#262B36] p-3 space-y-2"
        >
          <div className="h-3.5 w-3/4 rounded bg-gray-200 dark:bg-[#262B36]" />
          <div className="h-2.5 w-1/2 rounded bg-gray-200/70 dark:bg-[#1B1F27]" />
        </div>
      ))}
    </div>
  );
}
