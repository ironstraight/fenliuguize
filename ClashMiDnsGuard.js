// ClashMi/Mihomo JavaScript override for subscription profiles.
// Apply after GoodrulesWithFallback.ini conversion; routing rules stay intact.
function main(config) {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new TypeError("A Mihomo configuration object is required");
  }

  var domestic = [
    "https://dns.alidns.com/dns-query",
    "https://doh.pub/dns-query"
  ];
  var foreign = [
    "https://1.1.1.1/dns-query#RULES",
    "https://8.8.8.8/dns-query#RULES"
  ];
  var existingDns = config.dns && typeof config.dns === "object" && !Array.isArray(config.dns)
    ? config.dns
    : {};
  var fakeIpFilter = [
    "+.lan", "+.local", "+.localdomain", "+.localhost", "+.home.arpa",
    "+.arpa", "+.invalid", "+.test", "+.example", "localhost",
    "time.*.com", "time.*.gov", "time.*.edu.cn", "ntp.*.com", "+.pool.ntp.org",
    "+.ntp.org.cn", "stun.*.*", "stun.*.*.*", "stun.*.*.*.*",
    "+.stun.playstation.net", "+.stun.twilio.com", "+.turn.twilio.com",
    "+.srv.nintendo.net", "+.cdn.nintendo.net", "xbox.*.microsoft.com",
    "+.xboxlive.com", "+.captive.apple.com", "+.msftncsi.com",
    "+.msftconnecttest.com", "+.market.xiaomi.com",
    "localhost.ptlogin2.qq.com"
  ];

  // Keep explicit real-IP exceptions, but reject a catch-all that disables Fake-IP.
  if (existingDns["fake-ip-filter-mode"] !== "whitelist" &&
      Array.isArray(existingDns["fake-ip-filter"])) {
    existingDns["fake-ip-filter"].forEach(function(pattern) {
      if (typeof pattern === "string" && pattern !== "*" &&
          fakeIpFilter.indexOf(pattern) === -1) {
        fakeIpFilter.push(pattern);
      }
    });
  }

  // Merge nameserver-policy instead of replacing it: the subscription base
  // pins AI/YouTube/TikTok domains to foreign DoH; keep those entries and
  // only (re)set the geosite entry to domestic DoH.
  var policy = {};
  if (existingDns["nameserver-policy"] &&
      typeof existingDns["nameserver-policy"] === "object" &&
      !Array.isArray(existingDns["nameserver-policy"])) {
    Object.keys(existingDns["nameserver-policy"]).forEach(function (key) {
      policy[key] = existingDns["nameserver-policy"][key];
    });
  }
  policy["geosite:cn,private,apple,microsoft"] = domestic;

  config.ipv6 = false;
  config.dns = Object.assign({}, existingDns, {
    enable: true,
    listen: "127.0.0.1:1053",
    ipv6: false,
    "prefer-h3": false,
    "cache-algorithm": "arc",
    "use-hosts": true,
    "use-system-hosts": true,
    "respect-rules": false,
    "enhanced-mode": "fake-ip",
    "fake-ip-range": "198.18.0.1/16",
    "fake-ip-filter-mode": "blacklist",
    "fake-ip-filter": fakeIpFilter,
    "default-nameserver": ["223.5.5.5", "119.29.29.29"],
    nameserver: foreign,
    "nameserver-policy": policy,
    "proxy-server-nameserver": domestic
  });

  // Direct traffic follows nameserver-policy, including foreign DIRECT domains.
  delete config.dns.fallback;
  delete config.dns["fallback-filter"];
  delete config.dns["direct-nameserver"];
  delete config.dns["direct-nameserver-follow-policy"];

  // A client-side TUN is required to capture OS DNS; a subscription server cannot do it.
  config.tun = {
    enable: true,
    stack: "system",
    "auto-route": true,
    "auto-detect-interface": true,
    "strict-route": true,
    "dns-hijack": ["any:53", "tcp://any:53"]
  };

  // Tailscale trial (2026-12-09): let ClashMi join the Tailnet as a Mihomo
  // outbound, so one VPN tunnel carries both Clash proxying and Tailnet
  // access. iOS allows only one Packet Tunnel at a time, so the separate
  // Tailscale app must stay off while ClashMi is on.
  // No auth-key is stored here: this repository is public. The node joins
  // without one — on first Tailnet traffic Mihomo prints a login link in
  // its log (log-level must be info); open it once in a browser and the
  // identity is kept in the default state-dir afterwards. The node only
  // starts when a matching connection arrives, so it stays dormant until
  // Tailnet traffic is used. accept-routes lets it use subnet routes
  // advertised in the Tailnet (for example the home router). No exit-node
  // is set: only Tailnet traffic goes here, internet keeps the old groups.
  // The node and its group use different names on purpose: a proxy named
  // exactly like its group breaks Mihomo startup.
  var tailscaleProxyName = "private-network-node";
  var tailscaleGroupName = "🛜 Private Network";
  var tailscaleRules = [
    "DOMAIN-SUFFIX,ts.net," + tailscaleGroupName,
    "IP-CIDR,100.64.0.0/10," + tailscaleGroupName + ",no-resolve",
    // Home LAN, confirmed by Ethan 2026-12-09: 192.168.0.x (/24).
    "IP-CIDR,192.168.0.0/24," + tailscaleGroupName + ",no-resolve"
  ];
  if (!Array.isArray(config.proxies)) {
    config.proxies = [];
  }
  if (!Array.isArray(config["proxy-groups"])) {
    config["proxy-groups"] = [];
  }
  if (!Array.isArray(config.rules)) {
    config.rules = [];
  }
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
    if (config.proxies[i] && config.proxies[i].name === legacyProxyName) {
      config.proxies.splice(i, 1);
    }
  }
  for (var j = config["proxy-groups"].length - 1; j >= 0; j--) {
    if (config["proxy-groups"][j] && config["proxy-groups"][j].name === legacyGroupName) {
      config["proxy-groups"].splice(j, 1);
    }
  }
  var hasTailscaleProxy = config.proxies.some(function (proxy) {
    return proxy && proxy.name === tailscaleProxyName;
  });
  if (!hasTailscaleProxy) {
    config.proxies.push({
      name: tailscaleProxyName,
      type: "tailscale",
      udp: true,
      "accept-routes": true
    });
  }
  var hasTailscaleGroup = config["proxy-groups"].some(function (group) {
    return group && group.name === tailscaleGroupName;
  });
  if (!hasTailscaleGroup) {
    config["proxy-groups"].push({
      name: tailscaleGroupName,
      type: "select",
      proxies: [tailscaleProxyName]
    });
  }
  // Prepend the Tailnet rules ahead of every existing rule (including the
  // domestic ruleset that would otherwise send private addresses DIRECT),
  // removing any older copy first so re-applying the script is a no-op.
  var keptRules = config.rules.filter(function (rule) {
    return tailscaleRules.indexOf(rule) === -1 && legacyRules.indexOf(rule) === -1;
  });
  config.rules.splice.apply(config.rules, [0, config.rules.length].concat(tailscaleRules, keptRules));
  return config;
}
