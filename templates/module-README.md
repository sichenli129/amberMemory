# {{Module name}}

Copy to `<module>/README.md` and fill in. Do not write implementation status
here; it belongs in `CURRENT_VERSION.md`.

## Responsibility

{{One paragraph: what this module owns and what it explicitly does not.}}

## Public contract

{{The interfaces, types, or functions other modules may use. Everything else
is private.}}

## Components

- `{{file}}`: {{role}}

## Owned configuration, secrets, and data

{{Config keys, the specific secrets it receives, and data it owns (location,
schema owner, deletion path).}}

## Dependencies

{{Which contracts it depends on. It must not depend on outer layers.}}

## Failure behavior

{{Expected failures, how they are translated at the boundary, what degrades,
what fails closed.}}

## Testing

{{Where its tests live and what fakes they use.}}

## Disable, replace, remove

{{How to turn it off, swap its implementation, or delete it without breaking
the rest.}}
