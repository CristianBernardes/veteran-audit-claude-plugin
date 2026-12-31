## Architecture

- `solid`: a class or module with unrelated reasons to change; business rules tied to a framework or driver; an interface that forces empty methods.
- `design-patterns`: a pattern with no problem behind it, or a well-known problem solved by improvisation in several places.
- `yagni`: an abstraction with a single use, options nobody sets, code for a future that has not arrived.
- `separation`: database access in the view, business rules in the controller, presentation inside the domain.
- `domain`: one business rule spread over several places, so a change must be made in all of them.
- `consistency`: two ways to do the same thing with no recorded reason.
