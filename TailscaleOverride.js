// Tailscale 覆写脚本 —— ClashMi 与 iOS 官方 Clash 共用。
// 只注入 Tailscale 节点、策略组和三条规则，不改 DNS、不改 TUN、不改其他分组。
// ClashMi：核心设置 > 覆写 > 添加配置链接，贴下面链接，类型 js；
//   再到目标订阅的编辑里把核心覆写或追加覆写指向它。
//   注意 ClashMiDnsGuard.js 里已有同一份注入，两边同时用也不会重复加，
//   但 ClashMi 上没必要再加这个，DNS Guard 一个就够了。
// iOS 官方 Clash：配置中心 > 覆写库 > 添加这个脚本，
//   再到目标配置的 ⓘ > 配置覆写 > 覆写脚本 里点一下启用。
// 订阅更新后它会重新套用一次，所以节点、组、规则都不会被更新冲掉。
// auth-key 不填就走登录链接；想免登录就填自己的 key（只放手机上，别提交到仓库）。
function main(config) {
  var TAILSCALE_AUTH_KEY = "tskey-auth-REPLACE-WITH-YOUR-OWN-KEY";
  var tailscaleProxyName = "private-network-node";
  var tailscaleGroupName = "🛜 Private Network";
  var tailscaleRules = [
    "DOMAIN-SUFFIX,ts.net," + tailscaleGroupName,
    "IP-CIDR,100.64.0.0/10," + tailscaleGroupName + ",no-resolve",
    // Home LAN, confirmed 2026-12-09: 192.168.0.x (/24).
    "IP-CIDR,192.168.0.0/24," + tailscaleGroupName + ",no-resolve"
  ];
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new TypeError("A Mihomo configuration object is required");
  }
  if (!Array.isArray(config.proxies)) config.proxies = [];
  if (!Array.isArray(config["proxy-groups"])) config["proxy-groups"] = [];
  if (!Array.isArray(config.rules)) config.rules = [];
  // Rename cleanup (2026-12-14): drop the pre-rename node, group and rules
  // so existing configs do not keep the old names after a subscription update.
  var legacyProxyName = "tailscale-node";
  var legacyGroupName = "🛜 Tailscale";
  var legacyRules = [
    "DOMAIN-SUFFIX,ts.net," + legacyGroupName,
    "IP-CIDR,100.64.0.0/10," + legacyGroupName + ",no-resolve",
    "IP-CIDR,192.168.0.0/24," + legacyGroupName + ",no-resolve"
  ];
  for (var i = config.proxies.length - 1; i >= 0; i--) {
    if (config.proxies[i] && config.proxies[i].name === legacyProxyName) config.proxies.splice(i, 1);
  }
  for (var j = config["proxy-groups"].length - 1; j >= 0; j--) {
    if (config["proxy-groups"][j] && config["proxy-groups"][j].name === legacyGroupName) config["proxy-groups"].splice(j, 1);
  }
  var hasProxy = config.proxies.some(function (p) { return p && p.name === tailscaleProxyName; });
  if (!hasProxy) {
    var proxy = {
      name: tailscaleProxyName,
      type: "tailscale",
      udp: true,
      "accept-routes": true
    };
    if (TAILSCALE_AUTH_KEY && TAILSCALE_AUTH_KEY.indexOf("REPLACE") === -1) {
      proxy["auth-key"] = TAILSCALE_AUTH_KEY;
    }
    config.proxies.push(proxy);
  }
  var hasGroup = config["proxy-groups"].some(function (g) { return g && g.name === tailscaleGroupName; });
  if (!hasGroup) {
    config["proxy-groups"].push({
      name: tailscaleGroupName,
      type: "select",
      proxies: [tailscaleProxyName]
    });
  }
  var kept = config.rules.filter(function (r) { return tailscaleRules.indexOf(r) === -1 && legacyRules.indexOf(r) === -1; });
  config.rules.splice.apply(config.rules, [0, config.rules.length].concat(tailscaleRules, kept));
  return config;
}
