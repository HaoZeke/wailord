(function () {
  "use strict";
  window.antics = window.antics || { event: function () {} };
  document.addEventListener("click", function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== "function") return;
    var a = t.closest("a");
    if (a && a.hostname && a.hostname !== location.hostname) {
      window.antics.event("Outbound Link", { url: a.href });
    }
  });

  if (typeof navigator !== "undefined" && navigator.modelContext && typeof navigator.modelContext.registerTool === "function") {
    var reg = function (tool) {
      try {
        navigator.modelContext.registerTool(tool);
      } catch (_) {}
    };
    reg({
      name: "get_wailord_overview",
      description: "Return Wailord ORCA input generator overview, documentation URLs, and Markdown index endpoints.",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: async function () {
        return {
          name: "Wailord",
          url: "https://wailord.xyz/",
          index: "https://wailord.xyz/llms.txt",
          fullIndex: "https://wailord.xyz/llms-full.txt",
          repository: "https://github.com/HaoZeke/wailord"
        };
      }
    });
    reg({
      name: "get_wailord_index",
      description: "Fetch the Wailord Markdown documentation index.",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: async function () {
        var r = await fetch("/llms.txt");
        return await r.text();
      }
    });
  }
})();
