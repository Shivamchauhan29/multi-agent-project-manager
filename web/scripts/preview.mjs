import { build } from "esbuild"
import { readFile, writeFile } from "node:fs/promises"

// Build the exact dashboard component with a synthetic adapter and no network dependencies.
const result = await build({
  stdin: {
    contents: `
      import { createRoot } from "react-dom/client"
      import { Workspace } from "./app/workspace"
      import { createDemo } from "./app/demo"
      createRoot(document.getElementById("app")).render(<Workspace source={createDemo()} />)
    `,
    loader: "tsx", resolveDir: process.cwd(),
  },
  define: { "process.env.NODE_ENV": '"production"' },
  bundle: true, minify: true, write: false, jsx: "automatic",
})
const css = await readFile("app/globals.css", "utf8")
const script = result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script")
await writeFile("../Pilot.html", `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>Pilot · Local demo</title><style>${css}</style></head>
<body><div id="app"></div><script>${script}</script></body></html>`)
