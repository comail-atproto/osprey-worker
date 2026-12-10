def package_name:
  if .ecosystem == "PyPI" then .name | ascii_downcase | gsub("[-_.]+"; "-") else .name end;

def has_fix($package; $ids):
  any(.vulnerabilities[]?;
    (.id as $id | $ids | index($id)) != null and
    any(.affected[]?;
      .package.ecosystem == $package.ecosystem and
      (.package | package_name) == ($package | package_name) and
      any(.ranges[]? | select(.type == "ECOSYSTEM" or .type == "SEMVER") | .events[]?;
        (.fixed // "") != "")));

if type != "object" or (has("results") | not) or
   (.results != null and (.results | type) != "array")
then error("Invalid OSV image report")
else
  [
    (.results // [])[] | .packages[] | . as $entry | .package as $package |
    if (.vulnerabilities | length) > 0 and (.groups | length) == 0
    then error("OSV report has vulnerabilities without severity groups")
    else .groups[]?
    end |
    select(((.max_severity // "0") | if . == "" then 0 else tonumber end) >= 9) |
    .ids as $ids | select($entry | has_fix($package; $ids)) |
    {name: $package.name, ecosystem: $package.ecosystem, version: $package.version,
     score: .max_severity, ids: $ids}
  ] | unique
end
