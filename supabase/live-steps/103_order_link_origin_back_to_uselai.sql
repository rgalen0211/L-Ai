-- RETIRED 12-06 (BUILDER, under Ryan's 21:24 decision: uselai.com is shut down at its next renewal). This was the undo of live step 102: it set the
-- order delivery links back to https://uselai.com. A site that is going away is no undo, so this file now ALWAYS stops with one 'STOP:' sentence and
-- changes NOTHING. The file stays (not deleted) so its number is never reused and an old checklist that names it gets this answer, not a surprise.
-- If delivery links must move again, ask BUILDER for a new step to the new address.
do $do$
begin
  raise exception 'STOP: live step 103 is retired (uselai.com is being shut down, Ryan 12-06). Delivery links stay on https://ryagram.com. Nothing was changed.';
end $do$;
