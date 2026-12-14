const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "ClashMiDnsGuard.js"), "utf8");
const context = vm.createContext({});
vm.runInContext(source, context);
const main = context.main;

test("configures DNS capture and prepends the Tailscale group without touching other routing", () => {
  const proxies = [{ name: "Node A", type: "ss" }];
  const groups = [{ name: "Proxy", type: "select", proxies: ["Node A"] }];
  const rules = ["MATCH,Proxy"];
  const config = { proxies, "proxy-groups": groups, rules, dns: {
    enable: false,
    "fake-ip-filter": ["+.custom.lan", "*"],
    "direct-nameserver": ["https://doh.pub/dns-query"],
    fallback: ["https://doh.pub/dns-query"]
  } };

  assert.equal(main(config), config);
  assert.equal(config.proxies, proxies);
  assert.equal(config["proxy-groups"], groups);
  assert.equal(config.rules, rules);
  assert.equal(config.rules[0], "DOMAIN-SUFFIX,ts.net,🛜 Private Network");
  assert.equal(config.rules[1], "IP-CIDR,100.64.0.0/10,🛜 Private Network,no-resolve");
  assert.equal(config.rules[2], "IP-CIDR,192.168.0.0/24,🛜 Private Network,no-resolve");
  assert.equal(config.rules[3], "MATCH,Proxy");
  const tailscaleProxy = config.proxies.find((proxy) => proxy.name === "private-network-node");
  assert.equal(tailscaleProxy.type, "tailscale");
  assert.equal(tailscaleProxy.udp, true);
  assert.equal(tailscaleProxy["accept-routes"], true);
  assert.equal("auth-key" in tailscaleProxy, false);
  const tailscaleGroup = config["proxy-groups"].find((group) => group.name === "🛜 Private Network");
  assert.equal(tailscaleGroup.type, "select");
  assert.deepEqual(Array.from(tailscaleGroup.proxies), ["private-network-node"]);
  assert.equal(config.dns.enable, true);
  assert.equal(config.dns["enhanced-mode"], "fake-ip");
  assert.equal(config.dns.listen, "127.0.0.1:1053");
  assert.equal(config.dns["fake-ip-filter"].includes("+.custom.lan"), true);
  assert.equal(config.dns["fake-ip-filter"].includes("*"), false);
  assert.equal(config.dns["fake-ip-filter"].includes("+.home.arpa"), true);
  assert.equal("fallback" in config.dns, false);
  assert.equal("direct-nameserver" in config.dns, false);
  assert.equal(config.dns.nameserver.every(value => value.endsWith("#RULES")), true);
  assert.equal(config.dns["nameserver-policy"]["geosite:cn,private,apple,microsoft"].length, 2);
  assert.equal(Object.keys(config.dns["nameserver-policy"]).length, 1);
  assert.equal(config.ipv6, false);
  assert.equal(config.dns.ipv6, false);
  assert.equal(config.tun.enable, true);
  assert.equal(config.tun["strict-route"], true);
  assert.equal(config.tun["auto-route"], true);
  assert.deepEqual(Array.from(config.tun["dns-hijack"]), ["any:53", "tcp://any:53"]);
});

test("adds the Tailscale node and group to an empty config without an auth-key", () => {
  const config = {};
  main(config);
  assert.equal(config.proxies.length, 1);
  assert.equal(config.proxies[0].name, "private-network-node");
  assert.equal(config["proxy-groups"].length, 1);
  assert.equal(config["proxy-groups"][0].name, "🛜 Private Network");
  assert.deepEqual(Array.from(config.rules), [
    "DOMAIN-SUFFIX,ts.net,🛜 Private Network",
    "IP-CIDR,100.64.0.0/10,🛜 Private Network,no-resolve",
    "IP-CIDR,192.168.0.0/24,🛜 Private Network,no-resolve"
  ]);
  assert.equal(JSON.stringify(config).includes("auth-key"), false);
  assert.equal(JSON.stringify(config).includes("tskey"), false);
});

test("works on a node-only subscription and is stable on repeat application", () => {
  const config = { proxies: [{ name: "Node A" }] };
  main(config);
  const once = JSON.stringify(config);
  main(config);
  assert.equal(JSON.stringify(config), once);
});

test("rejects non-object configurations", () => {
  assert.throws(() => main(null), { name: "TypeError" });
  assert.throws(() => main([]), { name: "TypeError" });
});

test("removes the pre-rename node, group and rules", () => {
  const config = {
    proxies: [{ name: "Node A", type: "ss" }, { name: "tailscale-node", type: "tailscale" }],
    "proxy-groups": [
      { name: "Proxy", type: "select", proxies: ["Node A"] },
      { name: "🛜 Tailscale", type: "select", proxies: ["tailscale-node"] }
    ],
    rules: [
      "DOMAIN-SUFFIX,ts.net,🛜 Tailscale",
      "IP-CIDR,100.64.0.0/10,🛜 Tailscale,no-resolve",
      "IP-CIDR,192.168.0.0/24,🛜 Tailscale,no-resolve",
      "MATCH,Proxy"
    ]
  };
  main(config);
  assert.equal(config.proxies.some((proxy) => proxy.name === "tailscale-node"), false);
  assert.equal(config["proxy-groups"].some((group) => group.name === "🛜 Tailscale"), false);
  assert.equal(config["proxy-groups"].some((group) => group.name === "🛜 Private Network"), true);
  assert.equal(config.rules.some((rule) => rule.includes("🛜 Tailscale")), false);
  assert.equal(config.rules[3], "MATCH,Proxy");
});
