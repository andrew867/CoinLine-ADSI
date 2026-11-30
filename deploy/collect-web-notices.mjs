import fs from "node:fs";
import path from "node:path";

const lock = JSON.parse(fs.readFileSync("package-lock.json", "utf8"));
const notices = ["Third-party JavaScript dependencies used by the console build.\n"];
const libc = process.platform === "linux" ? (process.report.getReport().header.glibcVersionRuntime ? "glibc" : "musl") : null;
for (const entry of Object.keys(lock.packages).filter(p => p.startsWith("node_modules/")).sort()) {
  const directory = path.resolve(entry);
  const item = lock.packages[entry];
  if (!fs.existsSync(path.join(directory, "package.json")) && item.optional &&
      ((item.os && !item.os.includes(process.platform)) || (item.cpu && !item.cpu.includes(process.arch)) ||
       (item.libc && !item.libc.includes(libc)))) continue;
  const manifest = JSON.parse(fs.readFileSync(path.join(directory, "package.json"), "utf8"));
  let licenseDirectory = directory;
  let files = fs.readdirSync(directory).filter(name => /^(licen[cs]e|copying|notice)(\.|$)/i.test(name));
  const parent = manifest.name.startsWith("@esbuild/") ? "esbuild" : manifest.name.startsWith("@rollup/") ? "rollup" : null;
  if (!files.length && parent) {
    licenseDirectory = path.resolve("node_modules", parent);
    const owner = JSON.parse(fs.readFileSync(path.join(licenseDirectory, "package.json"), "utf8"));
    if (owner.version !== manifest.version) throw new Error(`Mismatched binary package license: ${entry}`);
    files = fs.readdirSync(licenseDirectory).filter(name => /^(licen[cs]e|copying|notice)(\.|$)/i.test(name));
  }
  if (!files.length) throw new Error(`Missing dependency license text: ${entry}`);
  notices.push(`\n${manifest.name} ${manifest.version}\nLicense: ${manifest.license || "See license text"}\n`);
  for (const name of files.sort()) notices.push(fs.readFileSync(path.join(licenseDirectory, name), "utf8"));
}
fs.writeFileSync("third-party-notices.txt", notices.join("\n"));
