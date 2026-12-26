# Changelog

[Unreleased]

## 0.3.0 - 2026-12-26

### Added

- `as_of` on `resolve`, `price`, `options`, and `products` is one timezone-aware instant. The provider zone turns it into the provider date. Catalog intervals are half-open on that date.
- `products()` lists catalog rows live on the provider date. Optional `country_code` filters that zone. `options()` stays the priced candidates for a weight.
- `envelopes.match` reports whether an envelope fits a product.

### Changed

- `resolve` keeps a product only when a price period contains the provider date. Each quote is priced from the live catalog.
- `max_weight` follows graph tiers that still have a price on that date.
- `mark()` prices the purchase on the current provider date.
- `identify` takes envelope `format` or face `width` and `height`.
- Catalogs that still ship `provider_rules` load. Those rules are unused.
- Runtime dependency is porto-data `>=0.8.0,<1.0.0`. Development dependency is porto-features `>=0.7.0,<1.0.0`.

### Removed

- Public `Dimensions`, and `dimensions` on `resolve`.
- Envelope `validate_for_product` and `resolve`. Use `envelopes.match`.
- CLI `identify --length` and `--thickness`.
- The `rules.json` loader. The Swiss thickness surcharge left with porto-data 0.8.0.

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
