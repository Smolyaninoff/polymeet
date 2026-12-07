import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useDecideApplication, useMeetingApplications } from "@/features/applications/hooks";
import { useMeeting } from "@/features/meetings/hooks";
import { apiPut } from "@/shared/api/client";

export function ApplicationsDialog({ meetingId, onClose }: { meetingId: number; onClose: () => void }) {
  const applications = useMeetingApplications(meetingId);
  const decision = useDecideApplication();
  const meeting = useMeeting(meetingId).data;
  const [openedAt] = useState(Date.now);
  const queryClient = useQueryClient();
  const canMark = meeting && (meeting.status === "finished" ||
    (meeting.status === "published" &&
      openedAt >= new Date(meeting.starts_at).getTime() + meeting.duration_minutes * 60_000));
  const attendance = useMutation({
    mutationFn: (mark: { application_id: number; present: boolean }) =>
      apiPut<void>(`/meetings/${meetingId}/attendance`, mark),
    onSuccess: async () => {
      await Promise.all([
        applications.refetch(),
        queryClient.invalidateQueries({ queryKey: ["my-events"] }),
        queryClient.invalidateQueries({ queryKey: ["meetings"] }),
        queryClient.invalidateQueries({ queryKey: ["meeting", meetingId] }),
      ]);
    },
  });
  const items = applications.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4">
      <section role="dialog" aria-modal="true" aria-label="Заявки" className="max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-xl bg-[#131a30] p-6 text-white">
        <div className="mb-4 flex justify-between"><h2>Заявки на встречу</h2><button onClick={onClose}>Закрыть</button></div>
        {applications.isLoading && <p>Загружаем заявки…</p>}
        {applications.error && <p role="alert">Не удалось загрузить заявки.</p>}
        {!applications.isLoading && items.length === 0 && <p>Заявок пока нет.</p>}
        {items.map((item) => <div key={item.id} className="border-t border-white/10 py-3">
          <p>{item.user.display_name} · {item.status}</p>
          {item.message && <p className="text-sm text-slate-400">{item.message}</p>}
          {canMark && item.status === "accepted" && <div className="mt-2 flex flex-wrap items-center gap-3">
            <span className="text-sm">{item.present === null ? "Явка не отмечена" : item.present ? "Присутствовал" : "Не присутствовал"}</span>
            <button disabled={attendance.isPending} className="rounded bg-blue-600 px-3 py-1"
              onClick={() => attendance.mutate({ application_id: item.id, present: true })}>Был</button>
            <button disabled={attendance.isPending} className="rounded bg-white/10 px-3 py-1"
              onClick={() => attendance.mutate({ application_id: item.id, present: false })}>Не был</button>
          </div>}
          {!canMark && (item.status === "pending" || item.status === "waitlist") && <div className="mt-2 flex gap-2">
            <button disabled={decision.isPending} className="rounded bg-blue-600 px-3 py-1" onClick={() => decision.mutate({ applicationId: item.id, input: { decision: "accepted" } })}>Принять</button>
            <button disabled={decision.isPending} className="rounded bg-white/10 px-3 py-1" onClick={() => decision.mutate({ applicationId: item.id, input: { decision: "rejected" } })}>Отклонить</button>
          </div>}
        </div>)}
        {decision.error && <p role="alert" className="text-red-400">{decision.error.message}</p>}
        {attendance.error && <p role="alert" className="text-red-400">{attendance.error.message}</p>}
        {applications.hasNextPage && <button onClick={() => void applications.fetchNextPage()}>Загрузить ещё</button>}
      </section>
    </div>
  );
}
