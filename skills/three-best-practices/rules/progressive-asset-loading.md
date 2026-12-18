# Progressive texture loading

Use this when an object is visible early but only needs detail up close,
or a feature currently blocks entry even though its first use is later.

1. Trace both the boot manifest and implicit requests from constructors,
   components, preload tags, warmup and materials copying another material's
   maps. Removing a manifest entry alone may change timing without saving
   a single request.
2. Pick the tier once per session. Resolve the same preview URL in the
   manifest and loader. Reuse smaller device maps when they survive the
   initial camera. Keep masks, lightmap gutters and data maps at the
   resolution their semantics require.
3. Start detail loading on the earliest reliable intent, such as approach,
   inspection or a shipment. Handle direct links, touch without hover,
   restored inventory and fast navigation. Trigger from the original object
   if batching swaps out its material. A preview tool may need to request
   detail explicitly because gameplay triggers never run there.
4. Keep shader topology, texture slots, color space, UV channels and
   filtering stable. Await preview attachment **and** all detail uploads,
   then swap a related color/normal pair together. Preserve the preview on
   failure. Never allow a late preview to overwrite a completed upgrade.
   Skip a tier when both URLs resolve to the same file.
5. Coalesce concurrent requests through the host cache. Make borrowed
   copies follow the swap, invalidate retained renders and guard late
   callbacks after teardown. Dispose owned placeholders only. Decide
   whether to retry failed upgrades and how long to retain both tiers.

Test cold boot, first use, repeat use, rapid close, delayed preview, one
failed detail map and restore straight into the feature. Verify actual
request counts, first-use frame spikes and retained memory.

For preview size P and detail size D, fresh boot saves D − P. A visitor
who loads both pays P extra over a full-only baseline. With upgrade
probability q, expected transfer is P + qD before caching. Count a shared
atlas once per scenario. Report the break-even separately from perceived
startup speed. Don't gate entry on device art without checking whether it
actually delays readiness.
