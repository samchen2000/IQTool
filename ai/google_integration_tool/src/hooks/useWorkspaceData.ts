/**
 * 整合 Calendar / Gmail / Drive 即時資料抓取與 Demo Mode 切換的 Hook。
 */
import { useCallback, useEffect, useState } from "react";
import {
  DEMO_DRIVE_FILES,
  DEMO_GMAIL_MESSAGES,
  getDemoCalendarEvents,
} from "../data/demoData";
import { WorkspaceApiError, normalizeCaughtError } from "../services/apiErrors";
import { createCalendarEvent, fetchUpcomingEvents } from "../services/calendarApi";
import { fetchDriveFiles } from "../services/driveApi";
import { fetchImportantMessages } from "../services/gmailApi";
import type {
  ApiError,
  CalendarEventItem,
  CreateCalendarEventInput,
  DriveFileItem,
  GmailMessageItem,
} from "../types/workspace";

export function useWorkspaceData(accessToken: string | null, demoMode: boolean) {
  const [events, setEvents] = useState<CalendarEventItem[]>([]);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [eventsError, setEventsError] = useState<ApiError | null>(null);

  const [messages, setMessages] = useState<GmailMessageItem[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [messagesError, setMessagesError] = useState<ApiError | null>(null);

  const [files, setFiles] = useState<DriveFileItem[]>([]);
  const [filesLoading, setFilesLoading] = useState(false);
  const [filesError, setFilesError] = useState<ApiError | null>(null);
  const [driveQuery, setDriveQuery] = useState("");

  const loadEvents = useCallback(async () => {
    if (demoMode) {
      setEventsError(null);
      setEvents(getDemoCalendarEvents());
      return;
    }
    if (!accessToken) {
      setEvents([]);
      setEventsError(null);
      return;
    }
    setEventsLoading(true);
    setEventsError(null);
    try {
      const list = await fetchUpcomingEvents(accessToken, 3);
      setEvents(list);
    } catch (err) {
      setEventsError(
        err instanceof WorkspaceApiError
          ? err.apiError
          : normalizeCaughtError(err, "Google Calendar")
      );
    } finally {
      setEventsLoading(false);
    }
  }, [accessToken, demoMode]);

  const loadMessages = useCallback(async () => {
    if (demoMode) {
      setMessagesError(null);
      setMessages(DEMO_GMAIL_MESSAGES);
      return;
    }
    if (!accessToken) {
      setMessages([]);
      setMessagesError(null);
      return;
    }
    setMessagesLoading(true);
    setMessagesError(null);
    try {
      const list = await fetchImportantMessages(accessToken, 5);
      setMessages(list);
    } catch (err) {
      setMessagesError(
        err instanceof WorkspaceApiError ? err.apiError : normalizeCaughtError(err, "Gmail")
      );
    } finally {
      setMessagesLoading(false);
    }
  }, [accessToken, demoMode]);

  const loadFiles = useCallback(
    async (query: string) => {
      if (demoMode) {
        setFilesError(null);
        const q = query.trim().toLowerCase();
        setFiles(
          q
            ? DEMO_DRIVE_FILES.filter((f) => f.name.toLowerCase().includes(q))
            : DEMO_DRIVE_FILES
        );
        return;
      }
      if (!accessToken) {
        setFiles([]);
        setFilesError(null);
        return;
      }
      setFilesLoading(true);
      setFilesError(null);
      try {
        const list = await fetchDriveFiles(accessToken, query, 6);
        setFiles(list);
      } catch (err) {
        setFilesError(
          err instanceof WorkspaceApiError
            ? err.apiError
            : normalizeCaughtError(err, "Google Drive")
        );
      } finally {
        setFilesLoading(false);
      }
    },
    [accessToken, demoMode]
  );

  // 並行載入 Calendar 與 Gmail
  useEffect(() => {
    void Promise.allSettled([loadEvents(), loadMessages()]);
  }, [loadEvents, loadMessages]);

  // Drive 即時搜尋具備 300ms Debounce
  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadFiles(driveQuery);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [driveQuery, loadFiles]);

  const addEvent = useCallback(
    async (input: CreateCalendarEventInput) => {
      if (demoMode) {
        const created: CalendarEventItem = {
          id: `demo-evt-${Date.now()}`,
          summary: input.summary.trim(),
          start: input.startIso,
          end: input.endIso,
          isAllDay: false,
          htmlLink: "https://calendar.google.com/",
        };
        setEvents((prev) => [created, ...prev]);
        return;
      }
      if (!accessToken) {
        throw new Error("請先登入 Google 帳號後再新增行程。");
      }
      const created = await createCalendarEvent(accessToken, input);
      setEvents((prev) => [created, ...prev]);
    },
    [accessToken, demoMode]
  );

  return {
    events,
    eventsLoading,
    eventsError,
    refreshEvents: () => void loadEvents(),
    addEvent,
    messages,
    messagesLoading,
    messagesError,
    refreshMessages: () => void loadMessages(),
    files,
    filesLoading,
    filesError,
    driveQuery,
    setDriveQuery,
    refreshFiles: () => void loadFiles(driveQuery),
  };
}
