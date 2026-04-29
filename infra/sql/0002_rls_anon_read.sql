-- =============================================================
-- Grant anon read access to api_logs for the dashboard.
-- The anon key is used by the Next.js dashboard for Realtime
-- subscriptions. Without this SELECT grant, the subscription
-- receives no rows even if Realtime is enabled.
--
-- Run this in the Supabase SQL editor.
-- =============================================================

-- Allow anon role to SELECT from api_logs (dashboard live log)
grant select on public.api_logs to anon;

-- Allow anon role to SELECT from documents and chunks (optional: for future doc browser)
grant select on public.documents to anon;
grant select on public.chunks to anon;
