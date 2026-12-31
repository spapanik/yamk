## Keys

The following list contains all the valid keys. The list is in the form:

`<key_name>: <value_type> (target types)`.

A target type starting with a tilde(~) is an invalid target, and "any" means that this key
is valid for all target types. Adding an invalid key is undefined behaviour that will either
be ignored, or raise an Exception.

#### phony: boolean (any)

If set to true, it turns the target to a phony target.

#### regex: boolean (any)

If set to true, it turns the target to a regex target.

#### requires: array of strings or tables (any)

An array of all the requirements for the target. The requirements that need to be built,
are guaranteed to be built before the target. If there is a valid way to resolve the whole
cookbook and keep them in order, then their order will be respected too.

To check a directory recursively for just one recipe, use a table with `target` and
`recursive` in place of the target name. Both forms can appear in the same list.

```toml
[archive]
requires = ["config.toml", { target = "src", recursive = true }]

[index]
requires = [{ target = "src", recursive = false }]
```

A change to `src/lib/module.py` can make `archive` out of date even when the timestamp of
`src` itself hasn't changed. The `index` recipe checks only the directory's own timestamp.
Omitting `recursive` uses the directory recipe's setting, which defaults to `false`.
`${.requirements}` still contains just the target names, in the order listed.

#### commands: array of strings (any)

The commands to build the target.

#### vars: table (any)

The variables specific to this target.

#### keep_ts: boolean (phony targets)

If set to true, this phony target will keep the timestamp when it was last built. In general,
a phony target will be built every time, but a phony target with `keep_ts` set to true, will
only be built if the kept timestamp is older than any of the timestamps of the requirements.

#### exists_only: boolean (any)

If set to true, this file will be built only if it doesn't exist. The check for the existence
is happening before any make command is run and there is a de-duplication step, but some care
should be taken into account if it's created as a side-effect of another target.

#### existence_command: string (phony targets)

If set to a non-empty string, it will execute this command to check if the phony target already
"exists". Upon an exit status of 0, the target is assumed to exist.

#### recursive: boolean (file targets)

For a directory, `true` uses the newest timestamp among the directory itself and all its
contents at any depth. The default is `false`, which uses the directory's own timestamp.

#### update: boolean (file targets)

If set to true, then yam will touch the file target after a successful
build. It's meant to be used with lockfiles, that they might not get
touched by the actual command if there is no need to do so.

#### echo: boolean (any)

By default, the commands are not echoed before they are run. If set to
true, they do.

#### allow_failures: boolean (any)

By default, a failing command will halt the execution of the recipe.
This will allow _yam_ to try and recover from the error. Allow_failures
doesn't guarantee that the execution will resume, because the nature of
the failure may not allow that.
