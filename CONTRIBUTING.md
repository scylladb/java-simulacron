# Contributing Guidelines

If you would like to contribute to the simulacron project, we would appreciate it!  Please be aware of the
following guidelines.

## Code formatting

We follow the [Google Java Style Guide](https://google.github.io/styleguide/javaguide.html). See
https://github.com/google/google-java-format for IDE plugins. The rules are not configurable.

The build will fail if the code is not formatted. To format all files from the command line, run:

```
mvn fmt:format
```

Some aspects are not covered by the formatter:
* imports: please configure your IDE to follow the guide (no wildcard imports, normal imports
  in ASCII sort order come first, followed by a blank line, followed by static imports in ASCII
  sort order).
* XML files: indent with two spaces and try to respect the column limit of 100 characters.

## Releasing

Releases are published from a merged, version-only pull request. Nothing is pushed to `master`; the
release tag points to the merged commit.

1. From a clean checkout of current `master`, generate the version change and push it to a
   `release/VERSION` branch of this repository (not a fork):

   ```
   git switch -c release/0.14.0.2 origin/master
   python3 scripts/release/release_pr.py prepare --version 0.14.0.2
   git commit -am 'Release 0.14.0.2'
   git push origin release/0.14.0.2
   ```

2. Open the pull request against `master`. Keep exactly one commit. The `Release PR` workflow
   recomputes the change and rejects any other difference, runs the tests and
   builds the release profile unsigned on the JDK used for publication. It has no release
   credentials.
3. After approval and a successful `Release PR validation` job, use **Squash and merge**. The
   organization requires signed commits, which GitHub's rebase merge does not create. If `master`
   advanced, update the branch and let validation run again first.
4. The merge starts the `Release` workflow. It checks the pull request and its validation, prepares
   the release with Maven from the parent of the merged commit, and stops unless the result equals
   the merged source exactly. It then tags the merged commit, publishes that tag to Maven Central
   and pushes only the tag. `master` may advance meanwhile without affecting the release.
5. Reopen development with an ordinary reviewed pull request. Another release cannot be prepared
   until it merges:

   ```
   python3 scripts/release/release_pr.py prepare-next --version 0.14.0.3-SNAPSHOT
   ```

If a merged release never started publishing, dispatch `Release` from `master` with its pull request
number; the same checks apply. Do not use this after a partial publication: check Maven Central
first. If Central has the version but the tag is missing, push an annotated tag for the merged
commit instead of publishing again:

```
git tag -a -m 'Release 0.14.0.2' 0.14.0.2 MERGED_COMMIT
git push origin refs/tags/0.14.0.2
```

`Release dry run` signs and stages an unpublished Central deployment from `master` or the predecessor
of a historical tag, with an optional `release-version`. It cannot push or publish.

## GitHub Issues & Pull Requests

This project uses GitHub issues to track requests and ongoing work.  If you have a request, simply
create a GitHub issue.  If you would like to add a feature, create an issue first, or if the issue
already exists, either assign the issue to yourself or add a comment.

For any change you make, please push your branch to this repository and create a pull request.
We will try to review it quickly.

There is an expectation that tests are added for any new functionality or if otherwise applicable.
