# Optional Converter context

`attr.converters.optional()` accepts ordinary callable converters, but fails
when wrapping an `attr.Converter` that requires instance and field context.

Update `optional()` so wrapped Converter instances receive the context they
require. Preserve the behavior for `None` and ordinary callable converters.
