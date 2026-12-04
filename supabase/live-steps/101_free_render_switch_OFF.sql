-- UNDO of live-steps/100: the free renders for checked matches go OFF at once (BUILDER 2026-12-04). Safe to run at any minute, and twice.
-- Nothing is deleted. New reports earn nothing while it is off; awards already earned stay HELD (not paid, not cancelled) and are paid by the next release once it is on again.
-- Your two numbers stay as they are. To cancel held awards too, that is a separate decision: ask CC1 and BUILDER (ryagram_private.match_label_award_cancel, one award at a time, with a reason).
update ryagram_private.match_label_rules set enabled = false where id;
select r.enabled as free_renders_on from ryagram_private.match_label_rules r where r.id;
