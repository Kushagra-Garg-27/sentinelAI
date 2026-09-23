"""
SentinelAI — Investigation Playbook Catalog.

Comprehensive, evidence-based standard operating procedures (SOPs) tailored to
the 8 fixed Indian cybercrime typologies. Grounded in Indian cyber legislation:
- Bharatiya Nyaya Sanhita (BNS, 2023) / IPC
- Information Technology Act (2000, as amended)
- Bharatiya Nagarik Suraksha Sanhita (BNSS, 2023) / CrPC
- RBI Master Directions on Cyber Fraud & Digital Payment Security
- MHA I4C / NCRP 1930 Citizen Financial Cyber Fraud Reporting Guidelines
"""

from typing import Any

PLAYBOOK_CATALOG: dict[str, dict[str, Any]] = {
    "digital_arrest": {
        "typology": "digital_arrest",
        "title": "Digital Arrest & State Authority Impersonation Playbook",
        "severity": "CRITICAL",
        "lead_agency_liaison": "State Cyber Cell, CBI Cyber Crime Division & I4C / MHA",
        "summary": "Targeted psychological confinement via spoofed video/voice calls impersonating CBI, ED, Mumbai Police, or Supreme Court officials with forged arrest warrants.",
        "statutory_provisions": [
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 318(4) [Cheating & dishonestly inducing delivery of property]",
            },
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 204 [Impersonating a public servant]",
            },
            {
                "act": "Information Technology Act, 2000",
                "section": "Section 66D [Cheating by personation using computer resource]",
            },
            {
                "act": "Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023",
                "section": "Section 106 / 107 [Seizure, attachment, and freezing of crime proceeds]",
            },
        ],
        "immediate_actions": [
            {
                "id": "da_act_01",
                "title": "Golden Hour CFCFRMS 1930 Account Lien",
                "priority": "P0",
                "sla_minutes": 30,
                "target_authority": "Citizen Financial Cyber Fraud Reporting and Management System (CFCFRMS / 1930)",
                "action_type": "freeze",
                "description": "Trigger immediate bank freeze/lien flag on the designated beneficiary mule account via 1930 gateway before second-hop RTGS/UPI dispersal.",
                "guidance": "Mule syndicates routinely layer funds across 3-5 bank hops within 45 minutes of receipt. Speed is critical.",
            },
            {
                "id": "da_act_02",
                "title": "Victim Physical De-escalation & Safe Contact",
                "priority": "P0",
                "sla_minutes": 45,
                "target_authority": "Local Police Station / Family Contact",
                "action_type": "victim_safety",
                "description": "Establish direct telephonic or physical contact with victim. Advise immediate termination of Skype/WhatsApp call and reassure of immunity.",
                "guidance": "Victims under digital arrest are subjected to continuous video confinement (up to 72 hours) and severe mental trauma. Do not leave victim unsupervised.",
            },
            {
                "id": "da_act_03",
                "title": "Preserve Telecom & IPDR Records (BNSS Sec 94)",
                "priority": "P1",
                "sla_minutes": 60,
                "target_authority": "Telecom Service Providers (Airtel / Jio / Vi / BSNL) & DoT",
                "action_type": "telecom_preservation",
                "description": "Issue Section 94 BNSS preservation notice to TSP/ISP for Call Detail Records (CDR), Tower CDR, and IP Detail Records (IPDR) of the caller MSISDN.",
                "guidance": "Request IMEI association to trace burner devices across DoT Sanchar Saathi (CEIR).",
            },
            {
                "id": "da_act_04",
                "title": "Video Intermediary Takedown & VoIP Tracing",
                "priority": "P1",
                "sla_minutes": 120,
                "target_authority": "Microsoft Skype LEA / Meta WhatsApp LEA",
                "action_type": "notice",
                "description": "Serve Law Enforcement Agency emergency disclosure request for account registration IP, device identifiers, and subscriber credentials.",
                "guidance": "Flag user handle for systematic police impersonation and counterfeit emblem usage.",
            },
            {
                "id": "da_act_05",
                "title": "Document Forged Judicial / Police Seals",
                "priority": "P2",
                "sla_minutes": 240,
                "target_authority": "State Forensic Science Laboratory (SFSL)",
                "action_type": "forensics",
                "description": "Analyze forged arrest warrants, CBI summonses, and RBI clearance certificates. Extract PDF metadata and font rendering artifacts.",
                "guidance": "Identify shared document templates across other pending digital arrest FIRs in state repository.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "da_ev_01",
                "category": "Financial",
                "item": "Bank statement with timestamped IMPS/NEFT/RTGS/UPI transaction UTR reference numbers",
                "required": True,
            },
            {
                "id": "da_ev_02",
                "category": "Telecom",
                "item": "Offender calling numbers, WhatsApp/Skype display names, and profile pictures with counterfeit uniforms",
                "required": True,
            },
            {
                "id": "da_ev_03",
                "category": "Digital",
                "item": "Digital copies of fake arrest orders, CBI arrest notices, or Supreme Court letters sent to victim",
                "required": True,
            },
            {
                "id": "da_ev_04",
                "category": "Multimedia",
                "item": "Screenshots or screen recordings of the fake police station backdrop or Skype video stream",
                "required": False,
            },
            {
                "id": "da_ev_05",
                "category": "Telecom",
                "item": "Cellular Tower ID and approximate geofence of the calling party if available via telecom nodal desk",
                "required": False,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "da_tmpl_freeze",
                "title": "Section 106/107 BNSS Emergency Account Freeze Mandate",
                "recipient_type": "Bank / Payment Aggregator Nodal Officer",
                "template_text": (
                    "To,\n"
                    "The Nodal Officer (Fraud Prevention & Cyber Operations),\n"
                    "Subject: URGENT NOTICE UNDER SECTION 106 & 107 BNSS, 2023 — EMERGENCY LIEN/FREEZE OF FRAUD PROCEEDS (CASE REF: #{case_id})\n\n"
                    "Sir/Madam,\n"
                    "In exercise of powers conferred under Section 106 & 107 of the Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023 and Section 91 CrPC, you are hereby directed to IMMEDIATELY FREEZE and place a total debit freeze/lien on the following account:\n\n"
                    "Beneficiary Account / UPI: {target_entity}\n"
                    "Defrauded Amount: Rs. {amount}\n"
                    "Victim Reference: {victim_name}\n"
                    "Transaction Reference (UTR): {utr_number}\n\n"
                    "The funds constitute proceeds of an ongoing Digital Arrest cyber syndicate impersonating law enforcement officers. You are also required to furnish within 24 hours the full KYC records, account opening documents, IP login logs, and subsequent outbound transaction ledgers.\n\n"
                    "Non-compliance will attract penal proceedings under Section 223 BNS (Disobedience to order duly promulgated by public servant).\n\n"
                    "Authorised Cyber Investigator / Analyst\n"
                    "SentinelAI Digital Operations"
                ),
            },
            {
                "id": "da_tmpl_cdr",
                "title": "Section 94 BNSS Telecom Preservation Request (CDR / IPDR)",
                "recipient_type": "Telecom Service Provider Nodal Officer",
                "template_text": (
                    "To,\n"
                    "The Nodal Officer (Law Enforcement Assistance),\n"
                    "Telecom Service Provider: {telecom_operator}\n\n"
                    "Subject: REQUISITION UNDER SECTION 94 BNSS, 2023 FOR PRESERVATION & PRODUCTION OF CDR/IPDR/CAF (CASE REF: #{case_id})\n\n"
                    "You are hereby directed to preserve and furnish the following subscriber details for MSISDN: {phone_number}:\n"
                    "1. Customer Application Form (CAF) along with verified PoA/PoI documents.\n"
                    "2. Call Detail Records (CDR) with Cell ID/Tower location for the past 90 days.\n"
                    "3. Internet Protocol Detail Records (IPDR) and NAT translation logs.\n"
                    "4. Current IMEI and alternate registered MSISDNs linked to subscriber.\n\n"
                    "Urgent action requested in public interest to dismantle an active cyber extortion ring.\n\n"
                    "Cyber Cell Operations Desk"
                ),
            },
        ],
        "disruption_guidance": "Digital arrest scams rely on complete isolation of the victim. Once the victim is contacted by genuine police or family, the scam collapses instantly. Rapid beneficiary account debit freeze within 2 hours saves 80%+ of victim funds.",
    },
    "customs_courier_scam": {
        "typology": "customs_courier_scam",
        "title": "Customs Courier & Illegal Parcel Interception Playbook",
        "severity": "HIGH",
        "lead_agency_liaison": "Customs Intelligence Unit, DRI & Indian Postal / Logistics Nodal Desks",
        "summary": "Victim is informed that an overseas parcel (FedEx, DHL, India Post) containing contraband, passports, or narcotics has been intercepted in their name, demanding customs clearance fees.",
        "statutory_provisions": [
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 318(4) [Cheating & dishonestly inducing delivery of property]",
            },
            {
                "act": "Customs Act, 1962",
                "section": "Section 132 / 135 [False declarations & evasion of duty]",
            },
            {
                "act": "Information Technology Act, 2000",
                "section": "Section 66D [Cheating by personation using computer resource]",
            },
        ],
        "immediate_actions": [
            {
                "id": "cc_act_01",
                "title": "Logistics Carrier Consignment Verification",
                "priority": "P0",
                "sla_minutes": 60,
                "target_authority": "FedEx / DHL / BlueDart / India Post Security Desk",
                "action_type": "notice",
                "description": "Cross-check fictitious consignment tracking ID with authorized logistics carrier databases to establish counterfeit shipment status.",
                "guidance": "Scammers provide legitimate-looking spoofed tracking portals (e.g., 'fedex-customs-tracking.in'). Verify root domain ownership.",
            },
            {
                "id": "cc_act_02",
                "title": "Nodal Bank Account Freezing",
                "priority": "P0",
                "sla_minutes": 45,
                "target_authority": "CFCFRMS 1930 / Receiving Bank",
                "action_type": "freeze",
                "description": "Issue urgent lien on the claimed 'Customs Verification Escrow Account' which is invariably a rented mule current account.",
                "guidance": "No government department or Customs authority accepts penalties via individual Savings or Current accounts.",
            },
            {
                "id": "cc_act_03",
                "title": "Spoofed Courier Domain Takedown",
                "priority": "P1",
                "sla_minutes": 120,
                "target_authority": "CERT-In & NCIIPC Incident Response",
                "action_type": "notice",
                "description": "Report phishing domain hosting counterfeit courier tracking or customs clearance certificates for DNS sinkholing.",
                "guidance": "Capture WHOIS and registrar telemetry for cross-case infrastructure mapping.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "cc_ev_01",
                "category": "Digital",
                "item": "Counterfeit consignment tracking number, SMS/WhatsApp delivery alert links",
                "required": True,
            },
            {
                "id": "cc_ev_02",
                "category": "Financial",
                "item": "Beneficiary account details provided under the guise of 'Customs Clearance Fee'",
                "required": True,
            },
            {
                "id": "cc_ev_03",
                "category": "Telecom",
                "item": "IVR automated recording or phone numbers of fake customs officials",
                "required": False,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "cc_tmpl_freeze",
                "title": "CFCFRMS Emergency Freeze Request — Fake Customs Mule Account",
                "recipient_type": "Bank Nodal Officer",
                "template_text": (
                    "URGENT FRAUD NOTICE: FREEZE BENEFICIARY ACCOUNT {target_entity} UNDER IT ACT 66D & BNS 318(4).\n"
                    "Case #{case_id}: Defrauded entity was coerced into transferring Rs. {amount} under false pretexts of customs clearance penalty.\n"
                    "Beneficiary is an unverified mule entity. Immediate lien mandated."
                ),
            }
        ],
        "disruption_guidance": "Inform the victim that Customs never contacts citizens via WhatsApp/IVR demanding money into individual bank accounts. Verify with official carrier portals.",
    },
    "investment_sebi_fraud": {
        "typology": "investment_sebi_fraud",
        "title": "SEBI-Spoofed Stock Trading & Fake IPO Investment Playbook",
        "severity": "HIGH",
        "lead_agency_liaison": "SEBI Enforcement Directorate, NSE/BSE Vigilance & FIU-IND",
        "summary": "Luring retail investors into fake VIP WhatsApp/Telegram trading groups, promises of 500%+ returns on institutional pre-IPO allocations, and rigged trading portals.",
        "statutory_provisions": [
            {
                "act": "SEBI Act, 1992",
                "section": "Section 12A [Prohibition of manipulative and deceptive devices]",
            },
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 318(4) [Cheating]",
            },
            {
                "act": "Banning of Unregulated Deposit Schemes Act, 2019",
                "section": "Section 3 / 21 [Banning of unregulated deposit schemes]",
            },
            {
                "act": "Prevention of Money Laundering Act (PMLA), 2002",
                "section": "Section 3 / 4 [Offence of money laundering]",
            },
        ],
        "immediate_actions": [
            {
                "id": "inv_act_01",
                "title": "Multi-Layer Mule Layering Interception",
                "priority": "P0",
                "sla_minutes": 30,
                "target_authority": "CFCFRMS 1930 & Corporate Current Account Desks",
                "action_type": "freeze",
                "description": "Freeze primary collection current accounts. Investment fraud involves large sums (Rs 10L - 5Cr) rapidly routed through bogus shell entity accounts.",
                "guidance": "Check ROC MCA master data for bogus directors associated with the receiving current accounts.",
            },
            {
                "id": "inv_act_02",
                "title": "Telegram / WhatsApp Group Intelligence Gathering",
                "priority": "P1",
                "sla_minutes": 90,
                "target_authority": "Cyber Threat Intelligence Unit",
                "action_type": "forensics",
                "description": "Extract group administrator phone numbers, UPI handles, fraudulent SEBI registration certificates, and APK download URLs.",
                "guidance": "Preserve complete chat export with media files before scam admins purge the channel.",
            },
            {
                "id": "inv_act_03",
                "title": "Bogus Trading App URL / APK Takedown",
                "priority": "P1",
                "sla_minutes": 180,
                "target_authority": "Google Play Protect / CERT-In / Hosting Providers",
                "action_type": "notice",
                "description": "Issue notice for blacklisting sideloaded fraudulent trading APKs (e.g. fake 'Goldman Sachs VIP', 'Morgan Stanley India' apps).",
                "guidance": "Submit hashes to VirusTotal and mobile threat intelligence partners.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "inv_ev_01",
                "category": "Financial",
                "item": "All transfer receipts, beneficiary bank accounts, and UPI VPA identifiers",
                "required": True,
            },
            {
                "id": "inv_ev_02",
                "category": "Digital",
                "item": "Screenshots of fake portfolio balance, ledger entries, and withdrawal rejection notices demanding 'taxes'",
                "required": True,
            },
            {
                "id": "inv_ev_03",
                "category": "Digital",
                "item": "Counterfeit SEBI registration certificates, FII advisory licences, and forged broker letterheads",
                "required": True,
            },
            {
                "id": "inv_ev_04",
                "category": "Telecom",
                "item": "Telegram group invite links, group admin handles, and WhatsApp group coordinator numbers",
                "required": False,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "inv_tmpl_sebi",
                "title": "FIU-IND / Bank Urgent Freeze Notice on Bogus Current Account",
                "recipient_type": "Bank AML / Compliance Officer",
                "template_text": (
                    "URGENT MANDATE UNDER PMLA, 2002 & SECTION 106 BNSS (CASE REF: #{case_id})\n"
                    "Account: {target_entity} (Branch: {branch_name})\n"
                    "Immediate debit freeze ordered. The account has been identified as a high-velocity aggregator for an illegal investment syndicate.\n"
                    "Submit Suspicious Transaction Report (STR) to FIU-IND and supply KYC packet within 24 hours."
                ),
            }
        ],
        "disruption_guidance": "Victims are often tricked into paying an additional 20-30% 'tax' or 'security deposit' to release their profits. Instruct victim under no circumstances to pay withdrawal unlock fees.",
    },
    "sextortion": {
        "typology": "sextortion",
        "title": "Sextortion & Cyber Blackmail Incident Playbook",
        "severity": "CRITICAL",
        "lead_agency_liaison": "Special Cyber Cell (Women & Child Safety Desk) & Intermediary LEA",
        "summary": "Victim receives a brief explicit video call, followed by extortion threats via WhatsApp demanding money under threat of circulating morphed/recorded clips to contacts.",
        "statutory_provisions": [
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 308 [Extortion]",
            },
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 351 [Criminal intimidation]",
            },
            {
                "act": "Information Technology Act, 2000",
                "section": "Section 67 / 67A [Punishment for publishing/transmitting obscene/sexually explicit material]",
            },
        ],
        "immediate_actions": [
            {
                "id": "sex_act_01",
                "title": "Psychological Reassurance & Immediate Block",
                "priority": "P0",
                "sla_minutes": 15,
                "target_authority": "Victim Assistance Unit",
                "action_type": "victim_safety",
                "description": "Reassure victim that paying will NOT stop the extortion. Direct victim to lock social media profiles and immediately block extortion numbers.",
                "guidance": "Extortionists operate on fear and shame. Conceding to the first demand guarantees escalating demands.",
            },
            {
                "id": "sex_act_02",
                "title": "Social Media Hash Matching & Content Shielding",
                "priority": "P0",
                "sla_minutes": 60,
                "target_authority": "StopNCII.org & Intermediary Safety Portals",
                "action_type": "notice",
                "description": "Generate digital perceptual hashes of the non-consensual intimate imagery (NCII) via StopNCII.org to prevent automated re-upload across Meta/YouTube/X.",
                "guidance": "Ensures proactive platform filtering before videos can be shared.",
            },
            {
                "id": "sex_act_03",
                "title": "UPI / Payment Drop Freezing",
                "priority": "P1",
                "sla_minutes": 60,
                "target_authority": "UPI Payment Aggregator / Bank",
                "action_type": "freeze",
                "description": "Freeze the UPI IDs provided for extortion payments. These typically route to rural Rajasthan/Haryana/Mewat mule networks.",
                "guidance": "Correlate VPA with known Mewat sextortion ring clusters.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "sex_ev_01",
                "category": "Telecom",
                "item": "Extortionist WhatsApp numbers, call logs, and timestamped blackmail messages",
                "required": True,
            },
            {
                "id": "sex_ev_02",
                "category": "Financial",
                "item": "UPI QR codes or VPAs sent for extortion payment",
                "required": True,
            },
            {
                "id": "sex_ev_03",
                "category": "Multimedia",
                "item": "Screenshots of threatening messages showing fake YouTube upload thumbnails or threats",
                "required": True,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "sex_tmpl_meta",
                "title": "Emergency Intermediary Content Removal Notice (IT Act Sec 79(3)(b))",
                "recipient_type": "Social Media Intermediary Grievance Officer",
                "template_text": (
                    "EMERGENCY NOTICE UNDER SECTION 79(3)(b) IT ACT & IT RULES 2021 (RULE 3(2)(b))\n"
                    "Case #{case_id}: Immediate 24-hour takedown requisition for non-consensual intimate material involving victim {victim_name}.\n"
                    "Offender handles/numbers: {phone_number}. Block accounts and preserve IP access logs."
                ),
            }
        ],
        "disruption_guidance": "Break the feedback loop: tell the victim never to transfer even a single rupee. Once extortionists realize no money is coming and the user is non-responsive, they move on.",
    },
    "lottery_scam": {
        "typology": "lottery_scam",
        "title": "Lottery & Counterfeit Prize Draw Playbook",
        "severity": "MEDIUM",
        "lead_agency_liaison": "State Cyber Crime Station & Postal Inspection",
        "summary": "Victim is informed they won Kaun Banega Crorepati (KBC), car lucky draws, or telecom lottery, requiring upfront payment of GST, registration, or processing fees.",
        "statutory_provisions": [
            {
                "act": "Lotteries (Regulation) Act, 1998",
                "section": "Section 4 / 5 [Prohibition of certain lotteries]",
            },
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 318(4) [Cheating]",
            },
            {
                "act": "Information Technology Act, 2000",
                "section": "Section 66D [Cheating by personation]",
            },
        ],
        "immediate_actions": [
            {
                "id": "lot_act_01",
                "title": "Beneficiary Account Lien & VPA Blacklist",
                "priority": "P0",
                "sla_minutes": 60,
                "target_authority": "CFCFRMS 1930 / NPCI",
                "action_type": "freeze",
                "description": "Freeze micro-mule accounts receiving 'processing fees' or 'GST clearance' payments.",
                "guidance": "Lottery scammers often rotate small UPI payments (Rs 5,000 - 25,000) across hundreds of mule accounts.",
            },
            {
                "id": "lot_act_02",
                "title": "WhatsApp Voice Note / Letterhead Analysis",
                "priority": "P1",
                "sla_minutes": 180,
                "target_authority": "Cyber Intelligence Unit",
                "action_type": "forensics",
                "description": "Identify synthetic audio recordings (fake Amitabh Bachchan / KBC manager voice notes) and forged Sony TV letters.",
                "guidance": "Check audio acoustic fingerprints against known KBC fraud campaigns.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "lot_ev_01",
                "category": "Multimedia",
                "item": "Counterfeit KBC lottery coupons, audio voice messages, or lottery certificates",
                "required": True,
            },
            {
                "id": "lot_ev_02",
                "category": "Financial",
                "item": "Payment screenshots and UPI transaction references",
                "required": True,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "lot_tmpl_upi",
                "title": "NPCI VPA Suspension Request for Fake Lottery Mule",
                "recipient_type": "NPCI / Payment Service Provider",
                "template_text": (
                    "REQUISITION: BLOCK VPA {target_entity} UNDER CYBER FRAUD PROTOCOL (CASE #{case_id})\n"
                    "The entity is actively collecting fraudulent lottery registration charges. Suspend VPA and freeze linked wallet/account."
                ),
            }
        ],
        "disruption_guidance": "Lottery scams rely on greed and upfront fee traps. Reassure the victim that genuine prizes never require advance payment.",
    },
    "job_fraud": {
        "typology": "job_fraud",
        "title": "Part-Time Job & Task-Based Prepaid Scam Playbook",
        "severity": "HIGH",
        "lead_agency_liaison": "State Cyber Crime Cell & FIU-IND",
        "summary": "Victims are recruited via Telegram/WhatsApp for simple tasks (liking YouTube videos, reviewing hotels/Google Maps), paid small initial sums, then trapped in high-value 'prepaid merchant tasks'.",
        "statutory_provisions": [
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 318(4) [Cheating]",
            },
            {
                "act": "Information Technology Act, 2000",
                "section": "Section 66D [Cheating by personation]",
            },
            {
                "act": "Banning of Unregulated Deposit Schemes Act, 2019",
                "section": "Section 3 / 21",
            },
        ],
        "immediate_actions": [
            {
                "id": "job_act_01",
                "title": "Rapid Mule Network Freezing",
                "priority": "P0",
                "sla_minutes": 45,
                "target_authority": "CFCFRMS 1930 & Nodal Banks",
                "action_type": "freeze",
                "description": "Freeze beneficiary accounts receiving high-tier 'prepaid investment' funds.",
                "guidance": "Task scam syndicates use corporate current accounts operated by Southeast Asian cyber-trafficking compounds.",
            },
            {
                "id": "job_act_02",
                "title": "Telegram Channel / Receptionist Handle Preserving",
                "priority": "P1",
                "sla_minutes": 120,
                "target_authority": "Telegram LEA Unit",
                "action_type": "notice",
                "description": "Preserve bot commands, dispatcher handles, and fake task web portals.",
                "guidance": "Task sites frequently mimic legit e-commerce brands like Amazon, Flipkart, or Booking.com.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "job_ev_01",
                "category": "Digital",
                "item": "Telegram task group screenshots showing assigned task codes and balance multipliers",
                "required": True,
            },
            {
                "id": "job_ev_02",
                "category": "Financial",
                "item": "Bank account receipts showing both initial payouts received (honeypot) and prepaid sums deposited",
                "required": True,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "job_tmpl_freeze",
                "title": "BNSS Section 106 Account Freeze for Task-Fraud Mule",
                "recipient_type": "Bank Nodal Officer",
                "template_text": (
                    "URGENT DEBIT FREEZE NOTICE: Case #{case_id}\n"
                    "Account {target_entity} is actively harvesting funds under deceptive part-time job/prepaid task schemes.\n"
                    "Place immediate lien and provide IP access telemetry."
                ),
            }
        ],
        "disruption_guidance": "Explain the honeypot mechanism to the victim: small payments (Rs 150-1,000) are paid upfront to build trust before asking for Rs 50,000 to Rs 10,00,000.",
    },
    "legitimate": {
        "typology": "legitimate",
        "title": "Legitimate / Benign Transaction Verification Playbook",
        "severity": "LOW",
        "lead_agency_liaison": "Bank Grievance Redressal / Internal Quality Assurance",
        "summary": "Case contains routine customer support inquiries, genuine commercial disputes, or normal banking transactions without coercion or fraudulent indicators.",
        "statutory_provisions": [
            {
                "act": "Consumer Protection Act, 2019",
                "section": "Section 2(7) [Consumer dispute resolution]",
            },
            {
                "act": "RBI Master Direction",
                "section": "Limiting Liability of Customers in Unauthorized Electronic Banking Transactions",
            },
        ],
        "immediate_actions": [
            {
                "id": "leg_act_01",
                "title": "Verify Absence of Threat Signals",
                "priority": "P2",
                "sla_minutes": 480,
                "target_authority": "Analyst Review Desk",
                "action_type": "victim_safety",
                "description": "Confirm that transcript, text, and transaction data contain no linguistic coercion, impersonation, or unverified beneficiary transfers.",
                "guidance": "Mark as false positive / benign to prevent accidental watchlist blacklisting of innocent entities.",
            },
            {
                "id": "leg_act_02",
                "title": "Redirect to Standard Banking Redressal",
                "priority": "P2",
                "sla_minutes": 720,
                "target_authority": "Bank Customer Ombudsman",
                "action_type": "notice",
                "description": "If user reported a delayed refund or merchant chargeback, guide towards bank ombudsman or standard dispute mechanism.",
                "guidance": "Do not treat commercial merchant disagreements as criminal cyber fraud.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "leg_ev_01",
                "category": "Financial",
                "item": "Official merchant invoice, chargeback reference, or customer care ticket",
                "required": True,
            }
        ],
        "statutory_notice_templates": [],
        "disruption_guidance": "No criminal intervention required. Ensure innocent merchant or customer accounts are cleared from investigative hold.",
    },
    "other_fraud": {
        "typology": "other_fraud",
        "title": "General Cyber Fraud & Phishing Incident Playbook",
        "severity": "MEDIUM",
        "lead_agency_liaison": "District Cyber Crime Cell & CERT-In",
        "summary": "Cyber incident involving phishing links, credit card OTP compromise, unauthorized remote desktop access, or unclassified fraud methods.",
        "statutory_provisions": [
            {
                "act": "Information Technology Act, 2000",
                "section": "Section 43 / 66 [Penalty for damage to computer system & hacking]",
            },
            {
                "act": "Bharatiya Nyaya Sanhita (BNS), 2023",
                "section": "Section 318(4) [Cheating]",
            },
        ],
        "immediate_actions": [
            {
                "id": "oth_act_01",
                "title": "Payment Channel & Beneficiary Lien",
                "priority": "P0",
                "sla_minutes": 60,
                "target_authority": "CFCFRMS 1930 / Bank Nodal Desk",
                "action_type": "freeze",
                "description": "Place lien on the beneficiary account identified in transaction telemetry.",
                "guidance": "Trace UTR and immediate outbound transfers.",
            },
            {
                "id": "oth_act_02",
                "title": "Malware & Phishing Link Triage",
                "priority": "P1",
                "sla_minutes": 180,
                "target_authority": "CERT-In Incident Triage",
                "action_type": "notice",
                "description": "Analyze malicious URLs or remote access apps (AnyDesk, TeamViewer, RustDesk) used during unauthorized access.",
                "guidance": "Report malicious links for telecom operator-level DNS blocking.",
            },
        ],
        "evidence_checklist": [
            {
                "id": "oth_ev_01",
                "category": "Financial",
                "item": "Transaction statement with UTR numbers and unauthorized debit timestamps",
                "required": True,
            },
            {
                "id": "oth_ev_02",
                "category": "Digital",
                "item": "Phishing URL, SMS sender header, or remote access session ID",
                "required": False,
            },
        ],
        "statutory_notice_templates": [
            {
                "id": "oth_tmpl_freeze",
                "title": "Section 106 BNSS General Cyber Fraud Freeze Request",
                "recipient_type": "Bank Nodal Officer",
                "template_text": (
                    "NOTICE UNDER SECTION 106 BNSS (CASE REF: #{case_id})\n"
                    "Place immediate lien on account {target_entity} regarding unauthorized debit of Rs. {amount}.\n"
                    "Provide beneficiary KYC and audit ledger."
                ),
            }
        ],
        "disruption_guidance": "Revoke remote desktop applications, reset all online banking credentials, and block compromised debit/credit cards immediately.",
    },
}


def get_playbook_definition(typology_label: str | None) -> dict[str, Any]:
    """
    Retrieve static playbook definition by typology label,
    defaulting to 'other_fraud' if unknown or unclassified.
    """
    label = (typology_label or "other_fraud").strip().lower()
    return PLAYBOOK_CATALOG.get(label, PLAYBOOK_CATALOG["other_fraud"])
