CREATE FUNCTION public.admin_list_trips() RETURNS TABLE(id uuid, name text, created_by uuid) LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$ BEGIN
IF NOT public.has_role((select auth.uid()), 'admin') THEN RAISE EXCEPTION 'Admin access required' USING ERRCODE='42501'; END IF;
RETURN QUERY SELECT t.id,t.name,t.created_by FROM public.trips t ORDER BY t.created_at DESC,t.id;
END $$;
CREATE FUNCTION public.admin_trip_people(_trip_id uuid) RETURNS TABLE(user_id uuid, email text, display_name text, member_id uuid, member_role text, whitelisted boolean) LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$ BEGIN
IF NOT public.has_role((select auth.uid()), 'admin') THEN RAISE EXCEPTION 'Admin access required' USING ERRCODE='42501'; END IF;
IF NOT EXISTS(SELECT 1 FROM public.trips WHERE id=_trip_id) THEN RAISE EXCEPTION 'Trip not found'; END IF;
RETURN QUERY SELECT p.id,a.email,p.display_name,tm.id,tm.role,true FROM public.allowed_emails a LEFT JOIN public.profiles p ON lower(p.email)=lower(a.email) LEFT JOIN public.trip_members tm ON tm.user_id=p.id AND tm.trip_id=_trip_id
UNION ALL SELECT p.id,p.email,p.display_name,tm.id,tm.role,false FROM public.trip_members tm JOIN public.profiles p ON p.id=tm.user_id WHERE tm.trip_id=_trip_id AND NOT EXISTS(SELECT 1 FROM public.allowed_emails a WHERE lower(a.email)=lower(p.email));
END $$;
CREATE FUNCTION public.admin_change_trip_member(_trip_id uuid, _user_id uuid, _action text) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$ DECLARE creator uuid; BEGIN
IF NOT public.has_role((select auth.uid()), 'admin') THEN RAISE EXCEPTION 'Admin access required' USING ERRCODE='42501'; END IF;
SELECT created_by INTO creator FROM public.trips WHERE id=_trip_id FOR UPDATE;
IF NOT FOUND THEN RAISE EXCEPTION 'Trip not found'; END IF;
IF _action='add' THEN
IF NOT EXISTS(SELECT 1 FROM public.profiles p JOIN public.allowed_emails a ON lower(a.email)=lower(p.email) WHERE p.id=_user_id) THEN RAISE EXCEPTION 'Only registered people on the allow list can be added'; END IF;
INSERT INTO public.trip_members(trip_id,user_id,role) VALUES(_trip_id,_user_id,'member') ON CONFLICT(trip_id,user_id) DO NOTHING;
ELSIF _action='remove' THEN
IF _user_id=creator THEN RAISE EXCEPTION 'The trip creator cannot be removed'; END IF;
DELETE FROM public.trip_members WHERE trip_id=_trip_id AND user_id=_user_id;
ELSE RAISE EXCEPTION 'Invalid membership action'; END IF;
END $$;
REVOKE ALL ON FUNCTION public.admin_list_trips(),public.admin_trip_people(uuid),public.admin_change_trip_member(uuid,uuid,text) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.admin_list_trips(),public.admin_trip_people(uuid),public.admin_change_trip_member(uuid,uuid,text) TO authenticated;