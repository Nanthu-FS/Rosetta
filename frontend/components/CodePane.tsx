"use client";

import { Highlight, type PrismTheme } from "prism-react-renderer";

const rosettaTheme: PrismTheme = {
  plain: { color: "#C2D0E6", backgroundColor: "transparent" },
  styles: [
    { types: ["comment", "prolog", "doctype", "cdata"], style: { color: "#46566f", fontStyle: "italic" } },
    { types: ["punctuation"], style: { color: "#7488a6" } },
    { types: ["keyword", "operator", "boolean"], style: { color: "#5B8CFF" } },
    { types: ["function", "function-variable"], style: { color: "#34E5A0" } },
    { types: ["string", "char", "attr-value"], style: { color: "#FFC15A" } },
    { types: ["number", "constant", "symbol"], style: { color: "#FF9E64" } },
    { types: ["class-name", "maybe-class-name", "builtin"], style: { color: "#7FC8FF" } },
    { types: ["tag", "deleted"], style: { color: "#FF5C72" } },
    { types: ["attr-name", "property"], style: { color: "#9bb4d6" } },
    { types: ["variable"], style: { color: "#C2D0E6" } },
  ],
};

export default function CodePane({
  code,
  language = "python",
  empty,
}: {
  code: string;
  language?: string;
  empty?: string;
}) {
  if (!code) {
    return (
      <div className="flex h-full items-center justify-center px-6 text-center text-sm text-fog-1">
        {empty ?? "Nothing here yet."}
      </div>
    );
  }
  return (
    <Highlight theme={rosettaTheme} code={code.trimEnd()} language={language as any}>
      {({ tokens, getLineProps, getTokenProps }) => (
        <pre className="mono overflow-auto p-0 text-[12.5px] leading-[1.65]">
          <code>
            {tokens.map((line, i) => {
              const lineProps = getLineProps({ line });
              return (
                <div
                  key={i}
                  {...lineProps}
                  className={`code-line group hover:bg-white/[0.02] ${lineProps.className ?? ""}`}
                >
                  <span className="select-none border-r border-line/60 px-3 text-right text-[11px] text-fog-1/50 group-hover:text-fog-1">
                    {i + 1}
                  </span>
                  <span className="pl-4 pr-4">
                    {line.map((token, key) => (
                      <span key={key} {...getTokenProps({ token })} />
                    ))}
                  </span>
                </div>
              );
            })}
          </code>
        </pre>
      )}
    </Highlight>
  );
}
