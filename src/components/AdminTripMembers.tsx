import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AlertDialog, AlertDialogContent, AlertDialogHeader, AlertDialogTitle, AlertDialogDescription, AlertDialogFooter, AlertDialogCancel, AlertDialogAction } from "@/components/ui/alert-dialog";
import { toast } from "sonner";

export function AdminTripMembers() {
  const qc = useQueryClient();
  const [tripId, setTripId] = useState("");
  const [removing, setRemoving] = useState<{ userId: string; name: string } | null>(null);
  const trips = useQuery({
    queryKey: ["admin-trips"],
    queryFn: async () => {
      const { data, error } = await supabase.rpc("admin_list_trips");
      if (error) throw error;
      return data;
    },
  });
  const people = useQuery({
    queryKey: ["admin-trip-people", tripId],
    enabled: Boolean(tripId),
    queryFn: async () => {
      const { data, error } = await supabase.rpc("admin_trip_people", { _trip_id: tripId });
      if (error) throw error;
      return data;
    },
  });
  const selectedTrip = trips.data?.find((trip) => trip.id === tripId);
  const change = useMutation({
    mutationFn: async ({ userId, action, trip }: { userId: string; action: "add" | "remove"; trip: string }) => {
      const { error } = await supabase.rpc("admin_change_trip_member", { _trip_id: trip, _user_id: userId, _action: action });
      if (error) throw error;
    },
    onSuccess: async (_, variables) => {
      toast.success(variables.action === "add" ? "Member added to trip" : "Member removed from trip");
      await qc.invalidateQueries();
    },
    onError: (error) => toast.error(error.message),
  });
  const members = people.data?.filter((person) => person.member_id) ?? [];
  const candidates = people.data?.filter((person) => !person.member_id && person.whitelisted) ?? [];

  return (
    <section className="mt-10 space-y-4 border-t border-border pt-6" aria-label="Trip membership">
      <h2 className="font-display text-2xl font-bold">Trip members</h2>
      <p className="text-sm text-muted-foreground">Choose any trip to add people from the allow list or remove members. People must create their account before you can add them.</p>
      {trips.isPending ? <p role="status">Loading trips…</p> : trips.isError ? <p role="alert">Could not load trips. <Button variant="outline" onClick={() => trips.refetch()}>Retry trips</Button></p> : !trips.data?.length ? <p className="text-sm text-muted-foreground">No trips yet.</p> : (
        <Select value={tripId} onValueChange={setTripId} disabled={change.isPending}>
          <SelectTrigger aria-label="Choose trip"><SelectValue placeholder="Choose a trip" /></SelectTrigger>
          <SelectContent>{trips.data.map((trip) => <SelectItem key={trip.id} value={trip.id}>{trip.name}</SelectItem>)}</SelectContent>
        </Select>
      )}
      {tripId && (people.isPending ? <p role="status">Loading people…</p> : people.isError ? <p role="alert">Could not load members. <Button variant="outline" onClick={() => people.refetch()}>Retry members</Button></p> : <>
        <h3 className="font-semibold">Current members ({members.length})</h3>
        <ul className="divide-y divide-border rounded-xl border border-border bg-card">
          {members.map((person) => <li key={person.member_id} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 p-3">
            <div className="min-w-0"><p className="truncate font-medium">{person.display_name || person.email}</p><p className="truncate text-xs text-muted-foreground">{person.email}</p></div>
            {person.user_id === selectedTrip?.created_by ? <span className="text-xs text-primary">Trip creator</span> : <Button variant="outline" size="sm" disabled={change.isPending} aria-label={`Remove ${person.email} from trip`} onClick={() => setRemoving({ userId: person.user_id, name: person.display_name || person.email })}>Remove</Button>}
          </li>)}
          {!members.length && <li className="p-3 text-sm text-muted-foreground">No members.</li>}
        </ul>
        <h3 className="font-semibold">Available on the allow list</h3>
        <ul className="divide-y divide-border rounded-xl border border-border bg-card">
          {candidates.map((person) => <li key={person.email} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 p-3">
            <div className="min-w-0"><p className="truncate font-medium">{person.display_name || person.email}</p><p className="truncate text-xs text-muted-foreground">{person.user_id ? person.email : "Has not created an account yet"}</p></div>
            <Button size="sm" disabled={!person.user_id || change.isPending} aria-label={`Add ${person.email} to trip`} onClick={() => change.mutate({ trip: tripId, userId: person.user_id, action: "add" })}>Add to trip</Button>
          </li>)}
          {!candidates.length && <li className="p-3 text-sm text-muted-foreground">Everyone on the allow list is already in this trip.</li>}
        </ul>
      </>)}
      <AlertDialog open={Boolean(removing)} onOpenChange={(open) => { if (!open) setRemoving(null); }}>
        <AlertDialogContent>
          <AlertDialogHeader><AlertDialogTitle>Remove member?</AlertDialogTitle><AlertDialogDescription>{removing?.name} will lose access to this trip. Existing expenses, splits, and settlements will be kept. This does not remove them from the allow list.</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter><AlertDialogCancel>Cancel</AlertDialogCancel><AlertDialogAction onClick={() => { if (removing) change.mutate({ trip: tripId, userId: removing.userId, action: "remove" }); }}>Remove member</AlertDialogAction></AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  );
}