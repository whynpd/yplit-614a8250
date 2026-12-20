CREATE OR REPLACE FUNCTION public.visible_profile_ids()
RETURNS SETOF uuid
LANGUAGE sql
STABLE SECURITY DEFINER
SET search_path TO 'public'
AS $$
  WITH my_trips AS (
    SELECT trip_id FROM public.trip_members WHERE user_id = (select auth.uid())
  )
  SELECT (select auth.uid())
  UNION SELECT tm.user_id FROM public.trip_members tm WHERE tm.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT e.payer_id FROM public.expenses e WHERE e.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT s.user_id FROM public.expense_splits s JOIN public.expenses e ON e.id = s.expense_id WHERE e.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT c.user_id FROM public.expense_comments c JOIN public.expenses e ON e.id = c.expense_id WHERE e.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT st.from_user FROM public.settlements st WHERE st.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT st.to_user FROM public.settlements st WHERE st.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT m.user_id FROM public.memories m WHERE m.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT b.user_id FROM public.market_bets b WHERE b.trip_id IN (SELECT trip_id FROM my_trips)
  UNION SELECT se.user_id FROM public.step_entries se WHERE se.trip_id IN (SELECT trip_id FROM my_trips)
$$;

REVOKE EXECUTE ON FUNCTION public.visible_profile_ids() FROM public, anon;
GRANT EXECUTE ON FUNCTION public.visible_profile_ids() TO authenticated, service_role;

DROP POLICY IF EXISTS "Profiles readable by authenticated" ON public.profiles;
CREATE POLICY "Profiles readable by self, trip mates and admins" ON public.profiles
  FOR SELECT TO authenticated
  USING (
    id = (select auth.uid())
    OR id IN (select public.visible_profile_ids())
    OR (select public.has_role((select auth.uid()), 'admin'::public.app_role))
  );

DROP POLICY IF EXISTS "Auth read app buckets" ON storage.objects;
DROP POLICY IF EXISTS "Auth upload app buckets" ON storage.objects;
DROP POLICY IF EXISTS "Trip members read member-photos" ON storage.objects;
DROP POLICY IF EXISTS "Trip members upload member-photos" ON storage.objects;

CREATE POLICY "Users read own folder in personal buckets" ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id IN ('avatars','trip-covers','receipts','mission-proofs')
    AND (owner_id = (select auth.uid())::text OR (storage.foldername(name))[1] = (select auth.uid())::text)
  );

CREATE POLICY "Users upload to own folder in personal buckets" ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id IN ('avatars','trip-covers','receipts','mission-proofs')
    AND (storage.foldername(name))[1] = (select auth.uid())::text
  );

CREATE POLICY "Trip members read memories files" ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id = 'memories'
    AND (
      owner_id = (select auth.uid())::text
      OR (storage.foldername(name))[1] IN (SELECT tm.trip_id::text FROM public.trip_members tm WHERE tm.user_id = (select auth.uid()))
    )
  );

CREATE POLICY "Trip members upload memories files" ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'memories'
    AND (storage.foldername(name))[2] = (select auth.uid())::text
    AND (storage.foldername(name))[1] IN (SELECT tm.trip_id::text FROM public.trip_members tm WHERE tm.user_id = (select auth.uid()))
  );

CREATE POLICY "Read member-photos allowed by photo rules" ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id = 'member-photos'
    AND (
      owner_id = (select auth.uid())::text
      OR (
        (storage.foldername(name))[1] IN (SELECT tm.trip_id::text FROM public.trip_members tm WHERE tm.user_id = (select auth.uid()))
        AND EXISTS (SELECT 1 FROM public.member_photos mp WHERE mp.storage_path = storage.objects.name)
      )
    )
  );

CREATE POLICY "Trip members upload own member-photos" ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'member-photos'
    AND storage.filename(name) LIKE (select auth.uid())::text || '-%'
    AND (storage.foldername(name))[1] IN (SELECT tm.trip_id::text FROM public.trip_members tm WHERE tm.user_id = (select auth.uid()))
  );