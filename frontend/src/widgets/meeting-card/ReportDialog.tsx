import { useMutation } from "@tanstack/react-query";
import { reportMeeting } from "@/features/moderation/api";

export function ReportDialog({ meeting, onClose }: { meeting: { id: number; title: string }; onClose: () => void }) {
  const report = useMutation({ mutationFn: (reason: string) => reportMeeting(meeting.id, reason) });
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4">
      <section role="dialog" aria-modal="true" aria-labelledby="report-title"
        className="w-full max-w-lg space-y-4 rounded-xl bg-[#131a30] p-6 text-white">
        <h2 id="report-title" className="font-semibold">Жалоба на встречу «{meeting.title}»</h2>
        {report.isSuccess ? <p role="status">Жалоба отправлена модератору.</p> : (
          <form id="report-form" onSubmit={(event) => {
            event.preventDefault();
            const reason = new FormData(event.currentTarget).get("reason");
            if (typeof reason === "string") report.mutate(reason);
          }}>
            <label className="block">Причина жалобы
              <textarea name="reason" required minLength={3} maxLength={1000} rows={4}
                className="w-full rounded border border-white/20 bg-background p-2" />
            </label>
            {report.error && <p role="alert" className="text-red-400">{report.error.message}</p>}
          </form>
        )}
        <div className="flex gap-4">
          {!report.isSuccess && <button type="submit" form="report-form" disabled={report.isPending}
            className="rounded bg-blue-600 px-3 py-1">Отправить</button>}
          <button type="button" onClick={onClose}>Закрыть</button>
        </div>
      </section>
    </div>
  );
}
