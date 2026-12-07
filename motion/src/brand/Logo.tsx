import React from "react";
import { LULLIA } from "./lullia";

/**
 * Official LULLIA lockup (símbolo + lettering) exactly as on lullia.com.br: the two SVGs are injected
 * unmodified; the lettering references the símbolo's gradient, so both are always rendered together.
 * `height` scales the lockup using the site's own proportions (lockup_css).
 */
export const LulliaLockup: React.FC<{ height: number; reveal?: number; showLettering?: boolean }> = ({ height, reveal = 1, showLettering = true }) => {
  const { simbolo_height, lettering_height, gap } = LULLIA.logo.lockup_css;
  const k = height / simbolo_height;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: gap * k, opacity: reveal }}>
      {/* Sizing only (the SVG markup itself is injected byte-for-byte). */}
      <style>{".lullia-logo-slot > svg { width: 100%; height: 100%; display: block; }"}</style>
      <div style={{ height: simbolo_height * k, width: simbolo_height * k * (1028 / 977), display: "flex" }} className="lullia-logo-slot" dangerouslySetInnerHTML={{ __html: LULLIA.logo.simbolo }} />
      {showLettering ? (
        <div style={{ height: lettering_height * k, width: lettering_height * k * (1974 / 319), display: "flex" }} className="lullia-logo-slot" dangerouslySetInnerHTML={{ __html: LULLIA.logo.lettering }} />
      ) : null}
    </div>
  );
};
