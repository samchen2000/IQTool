/**
 * Google Calendar API v3 服務：讀取今日起未來 3 天行程與快速建立新行程。
 */
import type { CalendarEventItem, CreateCalendarEventInput } from "../types/workspace";
import { WorkspaceApiError, normalizeCaughtError, normalizeHttpError } from "./apiErrors";

interface RawCalendarEvent {
  id?: string;
  summary?: string;
  start?: { dateTime?: string; date?: string };
  end?: { dateTime?: string; date?: string };
  htmlLink?: string;
  hangoutLink?: string;
}

function mapEvent(raw: RawCalendarEvent): CalendarEventItem {
  const isAllDay = Boolean(raw.start?.date && !raw.start?.dateTime);
  return {
    id: raw.id ?? crypto.randomUUID(),
    summary: raw.summary?.trim() || "（無標題行程）",
    start: raw.start?.dateTime ?? raw.start?.date ?? "",
    end: raw.end?.dateTime ?? raw.end?.date ?? "",
    isAllDay,
    htmlLink: raw.htmlLink,
    hangoutLink: raw.hangoutLink,
  };
}

export async function fetchUpcomingEvents(
  accessToken: string,
  daysAhead = 3
): Promise<CalendarEventItem[]> {
  const now = new Date();
  const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0);
  const endDate = new Date(startOfDay.getTime() + (daysAhead + 1) * 24 * 3600 * 1000);

  const params = new URLSearchParams({
    timeMin: startOfDay.toISOString(),
    timeMax: endDate.toISOString(),
    singleEvents: "true",
    orderBy: "startTime",
    maxResults: "15",
  });

  try {
    const res = await fetch(
      `https://www.googleapis.com/calendar/v3/calendars/primary/events?${params.toString()}`,
      { headers: { Authorization: `Bearer ${accessToken}` } }
    );
    if (!res.ok) {
      throw new WorkspaceApiError(await normalizeHttpError(res, "Google Calendar"));
    }
    const data = (await res.json()) as { items?: RawCalendarEvent[] };
    return (data.items ?? []).map(mapEvent);
  } catch (err) {
    throw new WorkspaceApiError(normalizeCaughtError(err, "Google Calendar"));
  }
}

export async function createCalendarEvent(
  accessToken: string,
  input: CreateCalendarEventInput
): Promise<CalendarEventItem> {
  try {
    const res = await fetch(
      "https://www.googleapis.com/calendar/v3/calendars/primary/events",
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          summary: input.summary.trim(),
          start: { dateTime: input.startIso },
          end: { dateTime: input.endIso },
        }),
      }
    );
    if (!res.ok) {
      throw new WorkspaceApiError(await normalizeHttpError(res, "Google Calendar"));
    }
    const created = (await res.json()) as RawCalendarEvent;
    return mapEvent(created);
  } catch (err) {
    throw new WorkspaceApiError(normalizeCaughtError(err, "Google Calendar"));
  }
}
