# Changelog

[Unreleased]

### Added

- `as_of` on `resolve`, `price`, `options`, `estimate`, and `products` is one aware instant; the provider zone turns it into the provider date.
- `products()` lists live catalog rows. `max_weight` follows live priced graph tiers. `envelopes.match` is public.
- Public `Dimensions` and `resolve` dimensions leave the SDK. Identify takes envelope `format` or face `width`/`height`. `ProductOption.format` and `Porto.format` are gone.
- Unused `rules.json` loader helpers leave with the Swiss thickness surcharge. Published catalogs that still ship `provider_rules` load without applying them.
- Heavy `mark_order` skips a catalog product that is not live on the provider date. Dated quote and service-price unit tests pin 2026-12-31.
- Dated wire unit tests read Internetmarke codes from the installed catalog graph.
- Loader, quote, envelope, and wire unit tests read the installed catalog instead of copying catalog JSON.

### Changed

- Resolve keeps a graph candidate only when a price period contains that date. Quotes are not cached, and one provider loader is reused. `mark()` prices the purchase at now. porto-data `>=0.8.0,<1.0.0`. porto-features `>=0.7.0,<1.0.0`.

## 0.2.0 - 2026-11-04

### Added

- `feature_kinds` on `Porto`, `PortoMark`, and `ServiceOption` lists the kinds of the purchased service.
- `PortoStatus` is the normalized carrier status, generated from `statuses.json`.
- `provider_raw` on `PortoMark` and `TrackingStatus` is a sanitized opaque payload.
- Deutsche Post tracks on the `shipment` wire when a base URL is set. Internetmarke does not poll.
- `last_update` is the latest carrier event time, and `status_changed_at` starts the current status.

### Changed

- `tracking_kind` is gone. A tracking number and `capabilities.track` are enough, and the wire id stays `shipment`.
- Unknown native codes stay unmapped: no `UNKNOWN`, and no coercion to `transit`.
- `occurred_kind` keeps an explicit offset or a zoneless local time. Poll time is not carrier time.
- Event identity prefers provider ids and sequences, and provider chronology owns the order.

### Deprecated

- `TrackingState` remains through 0.2.x. Use `PortoStatus`.
- `track_stamp` remains. Use `ProviderClient.track` on the `shipment` wire.

## 0.1.0 - 2026-08-28

Initial release
