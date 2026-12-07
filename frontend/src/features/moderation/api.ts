import { apiGet, apiPost } from "@/shared/api/client";

export type ReportStatus = "open" | "resolved" | "dismissed";

type Report = {
  id: number;
  meeting_id: number;
  reason: string;
  status: ReportStatus;
  resolution: string | null;
};

export function reportMeeting(meetingId: number, reason: string): Promise<Report> {
  return apiPost("/reports", { meeting_id: meetingId, reason });
}

export function fetchReports(status: ReportStatus, cursor?: string) {
  const params = new URLSearchParams({ status });
  if (cursor) params.set("cursor", cursor);
  return apiGet<{ items: Report[]; next_cursor: string | null }>(`/moderation/reports?${params}`);
}

export function resolveReport(id: number, status: Exclude<ReportStatus, "open">, resolution: string): Promise<Report> {
  return apiPost(`/moderation/reports/${id}/resolve`, { status, resolution });
}
