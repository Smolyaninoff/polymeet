import { useState } from "react";
import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchReports, resolveReport, type ReportStatus } from "@/features/moderation/api";
import { useAuth } from "@/features/auth/context";

const statuses = {
  open: "Новые",
  resolved: "Рассмотренные",
  dismissed: "Отклонённые",
} as const;

export function ReportsPage() {
  const { user } = useAuth();
  const client = useQueryClient();
  const [status, setStatus] = useState<ReportStatus>("open");
  const reports = useInfiniteQuery({
    queryKey: ["moderation-reports", status],
    queryFn: ({ pageParam }) => fetchReports(status, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: user?.role === 1,
  });
  const resolution = useMutation({
    mutationFn: ({ id, nextStatus, note }: { id: number; nextStatus: "resolved" | "dismissed"; note: string }) =>
      resolveReport(id, nextStatus, note),
    onSuccess: () => client.invalidateQueries({ queryKey: ["moderation-reports"] }),
  });
  if (user?.role !== 1) return <p>Раздел доступен модераторам.</p>;
  const items = reports.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <main className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-xl font-semibold">Жалобы на встречи</h1>
      <label className="flex items-center gap-3">
        Статус
        <select value={status} onChange={(event) => setStatus(event.target.value as ReportStatus)}
          className="rounded border border-white/20 bg-background p-2">
          {Object.entries(statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      {reports.isLoading && <p>Загружаем жалобы…</p>}
      {reports.error && <p role="alert">{reports.error.message}</p>}
      {resolution.error && <p role="alert">{resolution.error.message}</p>}
      {reports.isSuccess && items.length === 0 && <p>Жалоб с таким статусом нет.</p>}
      {items.map((report) => (
        <article key={report.id} className="space-y-2 rounded-xl border border-white/15 p-4">
          <h2 className="font-semibold">Жалоба №{report.id} · Встреча №{report.meeting_id}</h2>
          <p className="whitespace-pre-wrap">{report.reason}</p>
          {report.resolution && <p>Решение: {report.resolution}</p>}
          {report.status === "open" && (
            <form className="space-y-2" onSubmit={(event) => {
              event.preventDefault();
              const action = (event.nativeEvent as SubmitEvent).submitter;
              if (!(action instanceof HTMLButtonElement)) return;
              const note = new FormData(event.currentTarget).get("note");
              if (typeof note !== "string" || note.trim().length < 3) return;
              resolution.mutate({ id: report.id, nextStatus: action.value === "resolved" ? "resolved" : "dismissed", note });
            }}>
              <label className="block">Комментарий к решению
                <textarea name="note" required minLength={3} maxLength={1000}
                  className="block w-full rounded border border-white/20 bg-background p-2" />
              </label>
              <button type="submit" value="resolved" disabled={resolution.isPending}
                className="mr-3 rounded bg-blue-600 px-3 py-1 text-white">Закрыть жалобу</button>
              <button type="submit" value="dismissed" disabled={resolution.isPending}>Отклонить</button>
            </form>
          )}
        </article>
      ))}
      {reports.hasNextPage && <button disabled={reports.isFetchingNextPage} onClick={() => void reports.fetchNextPage()}>Загрузить ещё</button>}
    </main>
  );
}
