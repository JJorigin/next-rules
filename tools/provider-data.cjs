// The public text files are also the test fixtures. Keep large lists out of both templates.
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const cache = require("../data/sources/source-cache.json");
const groups = require("../data/meta/manifest.json").groups;
for (const [key, item] of Object.entries(cache.providers)) {
  if (!item.snapshot) continue;
  const meta = groups[key.replace(/^meta-/, "")];
  if (meta.path !== item.snapshot || !/^rules\/sets\/meta\/[a-z0-9-]+\.txt$/.test(meta.path))
    throw Error("Untrusted fixture path: " + key);
  const file = fs.readFileSync(path.join(__dirname, "..", meta.path));
  if (crypto.createHash("sha256").update(file).digest("hex") !== meta.sha256)
    throw Error("Unexpected digest: " + key);
  item.payload = file.toString("utf8").trimEnd().split("\n");
  if (!item.payload.length || item.payload.length !== meta.count) throw Error("Invalid snapshot: " + key);
}
module.exports = cache;
