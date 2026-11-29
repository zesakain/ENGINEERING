# Verified RFC Index (Domains D, E, F, J, L)

This index catalogues **canonical IETF Requests for Comments (RFCs)** mapped to Systems Engineering Academy Domains **D** (Networking), **E** (Firewall & Packet Processing), **F** (Core Services), **J** (Security Engineering), and **L** (Distributed & Cloud Systems).

All links point to the official IETF Datatracker (`https://datatracker.ietf.org/doc/html/rfcXXXX`).

---

## 1. IP, Addressing, and Subnetting (Domain D)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 791](https://datatracker.ietf.org/doc/html/rfc791) | Internet Protocol (IPv4) | IPv4 header format, TTL, fragmentation, protocol field |
| [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) | Address Allocation for Private Internets | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` |
| [RFC 3021](https://datatracker.ietf.org/doc/html/rfc3021) | Using 31-Bit Prefixes on IPv4 Point-to-Point Links | `/31` P2P addressing without network/broadcast waste |
| [RFC 4632](https://datatracker.ietf.org/doc/html/rfc4632) | Classless Inter-domain Routing (CIDR) | Prefix-based routing, VLSM, route aggregation |
| [RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598) | IANA-Reserved IPv4 Prefix for Shared Address Space | `100.64.0.0/10` (CGNAT) |
| [RFC 8200](https://datatracker.ietf.org/doc/html/rfc8200) | Internet Protocol, Version 6 (IPv6) Specification | IPv6 fixed 40-byte header, extension headers, minimum 1280-byte MTU |
| [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) | IP Version 6 Addressing Architecture | Unicast, multicast (`ff00::/8`), link-local (`fe80::/10`), loopback (`::1`) |
| [RFC 4193](https://datatracker.ietf.org/doc/html/rfc4193) | Unique Local IPv6 Unicast Addresses (ULA) | `fc00::/7` (`fd00::/8` locally assigned) |
| [RFC 5952](https://datatracker.ietf.org/doc/html/rfc5952) | A Recommendation for IPv6 Address Text Representation | Canonical lowercase and `::` zero-compression rules |

---

## 2. ICMP, ARP, Neighbor Discovery, and PMTUD (Domains D, E)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 792](https://datatracker.ietf.org/doc/html/rfc792) | Internet Control Message Protocol (ICMPv4) | Echo Request/Reply, Destination Unreachable, Time Exceeded |
| [RFC 4443](https://datatracker.ietf.org/doc/html/rfc4443) | Internet Control Message Protocol (ICMPv6) | Packet Too Big (Type 2), Destination Unreachable, Echo |
| [RFC 826](https://datatracker.ietf.org/doc/html/rfc826) | An Ethernet Address Resolution Protocol (ARP) | IPv4-to-MAC resolution on broadcast L2 domains |
| [RFC 4861](https://datatracker.ietf.org/doc/html/rfc4861) | Neighbor Discovery for IP version 6 (IPv6) | Router/Neighbor Solicitation & Advertisement (replaces ARP) |
| [RFC 4862](https://datatracker.ietf.org/doc/html/rfc4862) | IPv6 Stateless Address Autoconfiguration (SLAAC) | Host address generation from Router Advertisements |
| [RFC 1191](https://datatracker.ietf.org/doc/html/rfc1191) | Path MTU Discovery (IPv4) | `DF` bit + ICMP Fragmentation Needed blackhole avoidance |
| [RFC 8201](https://datatracker.ietf.org/doc/html/rfc8201) | Path MTU Discovery for IP version 6 | ICMPv6 Packet Too Big handling |

---

## 3. Transport Layer: TCP & UDP (Domains D, E)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 768](https://datatracker.ietf.org/doc/html/rfc768) | User Datagram Protocol (UDP) | Connectionless 8-byte header transport |
| [RFC 9293](https://datatracker.ietf.org/doc/html/rfc9293) | Transmission Control Protocol (TCP) | Consolidates TCP state machine, 3-way handshake, flow/congestion control (obsoletes RFC 793) |
| [RFC 7323](https://datatracker.ietf.org/doc/html/rfc7323) | TCP Extensions for High Performance | Window Scaling and Timestamps for high-BDP links |

---

## 4. DNS, DNSSEC, DHCP, and NTP (Domain F)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 1034](https://datatracker.ietf.org/doc/html/rfc1034) | Domain Names - Concepts and Facilities | Hierarchical namespace, delegation, recursive vs. iterative resolution |
| [RFC 1035](https://datatracker.ietf.org/doc/html/rfc1035) | Domain Names - Implementation and Specification | Wire format, RR types (`A`, `NS`, `CNAME`, `SOA`, `PTR`, `MX`), UDP/TCP port 53 |
| [RFC 6891](https://datatracker.ietf.org/doc/html/rfc6891) | Extension Mechanisms for DNS (EDNS(0)) | `OPT` pseudo-RR, >512-byte UDP payloads, DNSSEC OK (`DO`) bit |
| [RFC 4033](https://datatracker.ietf.org/doc/html/rfc4033) | DNS Security Introduction and Requirements | DNSSEC threat model and trust-anchor validation |
| [RFC 4034](https://datatracker.ietf.org/doc/html/rfc4034) | Resource Records for the DNS Security Extensions | `RRSIG`, `DNSKEY`, `DS`, `NSEC` record formats |
| [RFC 4035](https://datatracker.ietf.org/doc/html/rfc4035) | Protocol Modifications for the DNS Security Extensions | Resolver validation and signing rules |
| [RFC 7858](https://datatracker.ietf.org/doc/html/rfc7858) | DNS over Transport Layer Security (DoT) | Encrypted DNS over TLS (`853/tcp`) |
| [RFC 8484](https://datatracker.ietf.org/doc/html/rfc8484) | DNS Queries over HTTPS (DoH) | Encrypted DNS encapsulated in HTTPS |
| [RFC 2131](https://datatracker.ietf.org/doc/html/rfc2131) | Dynamic Host Configuration Protocol (DHCPv4) | DORA lease lifecycle, options, relay agents |
| [RFC 8415](https://datatracker.ietf.org/doc/html/rfc8415) | Dynamic Host Configuration Protocol for IPv6 (DHCPv6) | Stateful IPv6 addressing and prefix delegation |
| [RFC 5905](https://datatracker.ietf.org/doc/html/rfc5905) | Network Time Protocol Version 4 (NTPv4) | Clock strata, discipline algorithms, `123/udp` |

---

## 5. TLS, X.509 PKI, SSH, and LDAP (Domains F, J)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 8446](https://datatracker.ietf.org/doc/html/rfc8446) | The Transport Layer Security (TLS) Protocol Version 1.3 | 1-RTT handshake, forward secrecy, AEAD-only ciphers |
| [RFC 5246](https://datatracker.ietf.org/doc/html/rfc5246) | The Transport Layer Security (TLS) Protocol Version 1.2 | Legacy compatibility baseline |
| [RFC 5280](https://datatracker.ietf.org/doc/html/rfc5280) | Internet X.509 PKI Certificate and CRL Profile | SANs, Basic Constraints, Key Usage, path validation |
| [RFC 6960](https://datatracker.ietf.org/doc/html/rfc6960) | Online Certificate Status Protocol (OCSP) | Real-time certificate revocation checking |
| [RFC 8555](https://datatracker.ietf.org/doc/html/rfc8555) | Automatic Certificate Management Environment (ACME) | Automated `http-01` / `dns-01` certificate issuance |
| [RFC 4251](https://datatracker.ietf.org/doc/html/rfc4251) | The Secure Shell (SSH) Protocol Architecture | SSH security model (paired with RFC 4252, 4253, 4254) |
| [RFC 4510](https://datatracker.ietf.org/doc/html/rfc4510) | LDAP: Technical Specification Road Map | Umbrella specification for LDAPv3 |
| [RFC 4511](https://datatracker.ietf.org/doc/html/rfc4511) | LDAP: The Protocol | Bind, Search, Modify, Compare operations |
| [RFC 4513](https://datatracker.ietf.org/doc/html/rfc4513) | LDAP: Authentication Methods and Security Mechanisms | `StartTLS` (`389/tcp`), SASL, simple bind security |

---

## 6. Email: SMTP, IMAP, SPF, DKIM, and DMARC (Domain F)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 5321](https://datatracker.ietf.org/doc/html/rfc5321) | Simple Mail Transfer Protocol (SMTP) | Envelope (`MAIL FROM`, `RCPT TO`), MTA relay semantics |
| [RFC 5322](https://datatracker.ietf.org/doc/html/rfc5322) | Internet Message Format | Email headers (`From`, `Subject`, `Date`) and body syntax |
| [RFC 8314](https://datatracker.ietf.org/doc/html/rfc8314) | Cleartext Considered Obsolete: Use of TLS for Email | Implicit TLS on `465/tcp` (submission) and `993/tcp` (IMAPS) |
| [RFC 9051](https://datatracker.ietf.org/doc/html/rfc9051) | Internet Message Access Protocol (IMAP) - Version 4rev2 | Modern IMAP mailbox access (updates RFC 3501 IMAP4rev1) |
| [RFC 7208](https://datatracker.ietf.org/doc/html/rfc7208) | Sender Policy Framework (SPF) | Authorizing sending MTA IPs via DNS `TXT` records |
| [RFC 6376](https://datatracker.ietf.org/doc/html/rfc6376) | DomainKeys Identified Mail (DKIM) Signatures | Cryptographic signing of email headers and body |
| [RFC 7489](https://datatracker.ietf.org/doc/html/rfc7489) | DMARC | Alignment policy (`p=none/quarantine/reject`) over SPF and DKIM |

---

## 7. HTTP, Routing, Overlays, and IPsec (Domains D, F, L)

| RFC | Title | Key Relevance |
| :--- | :--- | :--- |
| [RFC 9110](https://datatracker.ietf.org/doc/html/rfc9110) | HTTP Semantics | Methods, status codes, headers, caching, content negotiation |
| [RFC 9112](https://datatracker.ietf.org/doc/html/rfc9112) | HTTP/1.1 | Wire syntax, chunked transfer, persistent connections |
| [RFC 9113](https://datatracker.ietf.org/doc/html/rfc9113) | HTTP/2 | Multiplexed binary framing, HPACK header compression |
| [RFC 9114](https://datatracker.ietf.org/doc/html/rfc9114) | HTTP/3 | HTTP semantics over QUIC |
| [RFC 4271](https://datatracker.ietf.org/doc/html/rfc4271) | A Border Gateway Protocol 4 (BGP-4) | Inter-AS path-vector routing, `179/tcp` |
| [RFC 2328](https://datatracker.ietf.org/doc/html/rfc2328) | OSPF Version 2 | IPv4 link-state IGP (SPF / Dijkstra) |
| [RFC 5340](https://datatracker.ietf.org/doc/html/rfc5340) | OSPF for IPv6 (OSPFv3) | Link-state routing for IPv6 |
| [RFC 4301](https://datatracker.ietf.org/doc/html/rfc4301) | Security Architecture for the Internet Protocol (IPsec) | AH, ESP, Security Associations (SA), SPD |
| [RFC 7296](https://datatracker.ietf.org/doc/html/rfc7296) | Internet Key Exchange Protocol Version 2 (IKEv2) | Automated IPsec key negotiation (`500/udp`, `4500/udp`) |
| [RFC 7348](https://datatracker.ietf.org/doc/html/rfc7348) | Virtual eXtensible Local Area Network (VXLAN) | L2-over-L3 UDP encapsulation (`4789/udp`) |

> **Note on WireGuard:** WireGuard is not an IETF RFC; its canonical specification is the formal protocol paper by Jason A. Donenfeld (*"WireGuard: Next Generation Kernel Network Tunnel"*, NDSS 2017) and the Linux kernel implementation (`net/wireguard`).
