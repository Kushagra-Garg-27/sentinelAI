/**
 * Client-side synthetic complaint generator for academic MVP testing on /intake.
 * Generates internally consistent, non-repeating synthetic complaint fixtures
 * across 10 scenario categories without touching any backend or LLM endpoints.
 */

export const CONNECTED_DEMO_FIXTURES = [
  {
    id: 'demo_ring_upi',
    upiIdentifier: 'demo.ring01@okaxis',
    phoneIdentifier: '9810011223',
    bankAccount: '',
    label: 'Ring cluster demo.ring01@okaxis / 9810011223',
  },
  {
    id: 'syndicate_mule_upi',
    upiIdentifier: 'syndicate.mule99@okhdfcbank',
    phoneIdentifier: '9810011223',
    bankAccount: 'SYN_BANK_RING4029',
    label: 'Mule cluster syndicate.mule99@okhdfcbank / 9810011223',
  },
  {
    id: 'ring_phone_only',
    upiIdentifier: 'demo.ring01@okaxis',
    phoneIdentifier: '9810011223',
    bankAccount: 'SYN_BANK_RING8814',
    label: 'Escrow ring demo.ring01@okaxis / 9810011223',
  },
];

const FIRST_NAMES = [
  'Aarav',
  'Meera',
  'Rohan',
  'Priya',
  'Siddharth',
  'Ananya',
  'Vikram',
  'Kavya',
  'Nikhil',
  'Shreya',
  'Aditya',
  'Nandini',
];

const CITIES = [
  'Bengaluru',
  'Pune',
  'Hyderabad',
  'Jaipur',
  'Ahmedabad',
  'Kochi',
  'Chandigarh',
  'Lucknow',
  'Nagpur',
  'Indore',
];

const UPI_PROVIDERS = ['okaxis', 'oksbi', 'okhdfcbank', 'ybl', 'ibl', 'paytm'];

const OFFICER_ALIASES = [
  'Inspector Deshmukh',
  'Sub-Inspector Nair',
  'Superintendent Verma',
  'Officer Kulkarni',
  'nodal supervisor Sharma',
];

const PARCEL_HUBS = [
  'Mumbai Air Cargo Terminal',
  'Delhi Foreign Post Office',
  'Chennai Port Clearance Desk',
  'Bengaluru Express Hub',
];

const BROKER_PLATFORMS = [
  'ApexQuant Institutional Desk',
  'Meridian Alpha Wealth Group',
  'Crestline Capital Block Portal',
  'VanguardEdge Margin Club',
];

const EMPLOYER_NAMES = [
  'Northstar Digital Ops',
  'BluePeak Logistics Pvt Ltd',
  'Crescent Cloud Support',
  'Saffron Media Evaluations',
];

const MERCHANT_LABELS = [
  'GreenGrocer Fresh Mart',
  'MetroBook Stationery',
  'CityCare Pharmacy',
  'QuickPrint Studio',
  'Horizon Electronics Service',
];

/**
 * Checks whether test autofill should be enabled in the current environment.
 * Disabled in standard production builds unless VITE_ENABLE_TEST_AUTOFILL is 'true'.
 */
export function isTestAutofillEnabled(env = import.meta.env) {
  if (!env) {
    return false;
  }
  return Boolean(env.DEV) || env.VITE_ENABLE_TEST_AUTOFILL === 'true';
}

/**
 * Deterministic PRNG (Mulberry32) so tests or specific seeds can reproduce fixtures.
 */
export function createSeededRng(seed) {
  let state = (Number(seed) >>> 0) || 1;
  return function next() {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function countWords(text) {
  return String(text || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;
}

function pick(rng, items) {
  return items[Math.floor(rng() * items.length)];
}

function randInt(rng, min, max) {
  return Math.floor(rng() * (max - min + 1)) + min;
}

function formatPastDate(daysAgo, referenceDate = new Date()) {
  const date = new Date(referenceDate.getTime());
  date.setUTCDate(date.getUTCDate() - daysAgo);
  return date.toISOString().slice(0, 10);
}

function makeSynPhone(rng) {
  const digits = randInt(rng, 100000, 999999);
  return `SYN_PHONE_${digits}`;
}

function makeSynBank(rng) {
  const digits = randInt(rng, 100000, 999999);
  return `SYN_BANK_${digits}`;
}

function makeSynUpi(rng, prefix) {
  const num = randInt(rng, 101, 999);
  const provider = pick(rng, UPI_PROVIDERS);
  return `syn.${prefix}${num}@${provider}`;
}

function makeSynUtr(rng, mode) {
  const prefix = mode === 'connected' ? 'SYNUTR9' : 'SYNUTR';
  const digits = randInt(rng, 10000000, 99999999);
  return `${prefix}${digits}`;
}

function buildIdentifiers(rng, mode, specs) {
  if (mode === 'connected') {
    const fixture = pick(rng, CONNECTED_DEMO_FIXTURES);
    return {
      phoneIdentifier: specs.includePhone ? fixture.phoneIdentifier : '',
      upiIdentifier: specs.includeUpi ? fixture.upiIdentifier : '',
      bankAccount: specs.includeBank ? fixture.bankAccount || makeSynBank(rng) : '',
      connectedTag: fixture.label,
    };
  }
  return {
    phoneIdentifier: specs.includePhone ? makeSynPhone(rng) : '',
    upiIdentifier: specs.includeUpi ? makeSynUpi(rng, specs.upiPrefix || 'case') : '',
    bankAccount: specs.includeBank ? makeSynBank(rng) : '',
    connectedTag: null,
  };
}

function selectOutcome(rng, options) {
  return pick(rng, options);
}

/**
 * 10 scenario categories matching the specification, each with 3 distinct multi-paragraph
 * narrative structures (100-180 words) and strict internal field consistency.
 */
export const SCENARIO_CATEGORIES = [
  {
    id: 'digital_arrest',
    label: 'Digital arrest / fake police impersonation',
    fraudEligible: true,
    evidenceHint: 'Optional match: synthetic_digital_arrest_call.wav (already used by sample ring case)',
    templates: [
      (ctx) => {
        const outcome = selectOutcome(ctx.rng, ['transferred', 'refused']);
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: outcome === 'transferred' || ctx.rng() > 0.35,
          includeBank: ctx.rng() > 0.4,
          upiPrefix: 'escrow',
        });
        const amount = randInt(ctx.rng, 75, 240) * 1000;
        const utr = outcome === 'transferred' ? makeSynUtr(ctx.rng, ctx.mode) : '';
        const refClause = outcome === 'transferred'
          ? `Fearing an immediate non-bailable warrant, the complainant initiated an INR ${amount.toLocaleString('en-IN')} verification transfer${ids.upiIdentifier ? ` to UPI ${ids.upiIdentifier}` : ` to account ${ids.bankAccount}`} under UTR ${utr} before noticing mismatched badge seals.`
          : `Although the caller pressured the complainant to remit INR ${amount.toLocaleString('en-IN')} for treasury clearance, the victim doubted the irregular video room setup, refused payment, and disconnected.`;
        return {
          title: `Coercive Video Warrant & Escrow Demand — ${ctx.city}`,
          description: `At 10:15 AM on ${ctx.date}, ${ctx.victim} in ${ctx.city} received an automated IVR warning claiming three SIM cards registered under their Aadhaar had triggered a narcotics inquiry in Mumbai. Within four minutes, the call routed to ${ids.phoneIdentifier} where a person posing as ${ctx.officer} displayed a forged department circular over video chat. The caller claimed the bank balance faced imminent freeze unless ${ctx.victim} remained on continuous camera surveillance, dubbed a "digital custody verification". The caller cited fabricated case docket DKT-${randInt(ctx.rng, 4100, 9899)} and prohibited contacting family members while screening financial statements. ${refClause} Screenshots of the call log and fabricated warrant header were preserved prior to filing this complaint.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Channel: Audio + video call (${ids.phoneIdentifier}) | Transfer status: ${outcome === 'transferred' ? 'Remitted under coercion' : 'Blocked by victim'} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
          upiPrefix: 'audit',
        });
        const amount = randInt(ctx.rng, 110, 320) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Impersonated Cyber Cell Audit Freeze Threat — ${ctx.city}`,
          description: `${ctx.victim}, a resident of ${ctx.city}, answered an incoming call from ${ids.phoneIdentifier} at 02:40 PM on ${ctx.date}. An individual claiming to represent a Special Financial Intelligence Taskforce alleged that an unauthorized money-laundering account was traced to ${ctx.victim}'s PAN record. The caller instructed ${ctx.victim} to sit alone in a locked room during a recorded video interrogation and warned against visiting any local police station, insisting compliance was mandatory to lift an electronic arrest order. After ninety minutes of psychological pressure, the caller directed a "refundable RBI verification audit" of INR ${amount.toLocaleString('en-IN')} into ${ids.bankAccount}. ${ctx.victim} initiated transaction reference ${utr}, which triggered an alert from a relative afterward. The caller disconnected when asked for an official written FIR copy.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Channel: Phone & video interrogation (${ids.phoneIdentifier}) | Instrument: Bank transfer ${ids.bankAccount} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'bond',
        });
        const amount = randInt(ctx.rng, 45, 95) * 1000;
        return {
          title: `Pre-Dawn Surveillance Call & Surety Bond Pressure`,
          description: `Around 07:05 AM on ${ctx.date}, ${ctx.victim} in ${ctx.city} received repeated calls from ${ids.phoneIdentifier} asserting that an enforcement squad had sealed their name in a courier-linked money trail. Using stern legal jargon, the caller posing as ${ctx.officer} demanded continuous screen visibility for an "e-custody clearance" and flashed an illegible warrant card. When ${ctx.victim} explained they could not confirm the badge number on an official directory, the caller threatened immediate arrest within two hours unless INR ${amount.toLocaleString('en-IN')} was placed into ${ids.upiIdentifier} as a temporary surety bond. Suspicious of the demand for a personal UPI handle instead of a court portal, ${ctx.victim} refused to send any money, noted the identifier details, and reported the coercion attempt immediately.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Channel: Voice + Messaging (${ids.phoneIdentifier}) | Payment outcome: No transfer made | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'customs_courier',
    label: 'Courier or customs scam',
    fraudEligible: true,
    evidenceHint: 'Optional match: synthetic_escrow_notice.png',
    templates: [
      (ctx) => {
        const outcome = selectOutcome(ctx.rng, ['transferred', 'refused']);
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'customs',
        });
        const amount = randInt(ctx.rng, 28, 84) * 1000;
        const utr = outcome === 'transferred' ? makeSynUtr(ctx.rng, ctx.mode) : '';
        const paySentence = outcome === 'transferred'
          ? `${ctx.victim} initially transferred INR ${amount.toLocaleString('en-IN')} to ${ids.upiIdentifier} (UTR ${utr}) after receiving an edited seizure memo, before recognizing grammar errors on the seal.`
          : `${ctx.victim} halted before authorizing INR ${amount.toLocaleString('en-IN')} to ${ids.upiIdentifier} when the official courier helpline confirmed no shipment existed under that name.`;
        return {
          title: `International Parcel Detention & Customs Penalty Claim`,
          description: `On ${ctx.date} at 11:20 AM, ${ctx.victim} in ${ctx.city} received an automated alert followed by a live call from ${ids.phoneIdentifier} stating an international parcel dispatched in their name was intercepted at ${ctx.hub}. The caller claimed customs inspectors discovered expired passports, five debit cards, and illicit contraband inside an airbill package bound for Southeast Asia. Although ${ctx.victim} stated they had never booked an overseas shipment, the caller insisted identity misuse required immediate customs adjudication clearance and an instant demurrage deposit of INR ${amount.toLocaleString('en-IN')}. ${paySentence} Call recordings and the tracking reference provided by the caller have been documented for inspection.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Parcel hub cited: ${ctx.hub} | Contact: ${ids.phoneIdentifier} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
          upiPrefix: 'duty',
        });
        const amount = randInt(ctx.rng, 32, 76) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Alleged Seized Airway Bill & Duty Deposit Demand`,
          description: `${ctx.victim}, residing in ${ctx.city}, reported receiving an automated SMS and follow-up call from ${ids.phoneIdentifier} on ${ctx.date} claiming an international courier parcel booked via ${ctx.hub} contained undeclared foreign currency and forged documents. Individuals switching between "courier security" and "customs inspector" claimed the consignor details matched ${ctx.victim}'s Aadhaar and mobile banking profile. Under threat of airport customs blacklisting and imminent police escalation, ${ctx.victim} was instructed to remit INR ${amount.toLocaleString('en-IN')} to designated clearance account ${ids.bankAccount} to generate a temporary no-objection receipt. Within fifteen minutes, ${ctx.victim} completed transfer ${utr}. When the caller requested a second fee for diplomatic clearance, ${ctx.victim} contacted their bank to raise a fraud dispute and logged all communication timestamps.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Channel: SMS + Call (${ids.phoneIdentifier}) | Beneficiary account: ${ids.bankAccount} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'parcel',
        });
        const amount = randInt(ctx.rng, 14, 39) * 1000;
        return {
          title: `Fake Customs Hold & Redirection Fee Solicitation`,
          description: `At 04:10 PM on ${ctx.date}, an unknown caller using ${ids.phoneIdentifier} contacted ${ctx.victim} in ${ctx.city}, asserting that a gift parcel arriving through ${ctx.hub} had failed automated X-ray inspection and incurred a mandatory penalty under international postal customs rules. Within five minutes, the speaker forwarded an unofficial PDF invoice bearing an invalid payment QR graphic and urged ${ctx.victim} to scan and remit INR ${amount.toLocaleString('en-IN')} toward ${ids.upiIdentifier} within thirty minutes to avoid legal escalation and warehouse seizure. When ${ctx.victim} asked for an airway bill number, the caller refused and threatened to dispatch local police. Checking the official courier tracking portal directly showed zero active shipments linked to ${ctx.victim}'s name or residential address. No funds were transferred, and the spoofed notice screenshot was preserved for review.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Channel: Call + Messaging PDF | Transfer outcome: Declined before payment | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'investment_sebi',
    label: 'Investment or trading fraud',
    fraudEligible: true,
    evidenceHint: 'Optional match: synthetic_escrow_notice.png',
    templates: [
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: true,
          upiPrefix: 'trade',
        });
        const amount = randInt(ctx.rng, 150, 480) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `IPO Block Allocation & Institutional Trading Group Loss`,
          description: `Over a ten-day period culminating on ${ctx.date}, ${ctx.victim} in ${ctx.city} was added without consent to an invitation messaging channel operated via ${ids.phoneIdentifier} promoting guaranteed pre-IPO share allotments under "${ctx.broker}". Group administrators shared fabricated daily profit ledgers and persuaded ${ctx.victim} to sideload an APK trading dashboard displaying simulated returns of twelve percent per week. After depositing a small starter sum of INR 10,000 that unlocked a tiny test payout, ${ctx.victim} felt reassured and transferred INR ${amount.toLocaleString('en-IN')} across ${ids.upiIdentifier} and bank account ${ids.bankAccount} under transaction reference ${utr}. When ${ctx.victim} later requested withdrawal of the displayed capital gains, platform support froze the wallet and demanded an additional twenty percent "SEBI institutional clearance tax" upfront, prompting immediate suspicion and filing of this complaint.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Promoted desk: ${ctx.broker} | Withdrawal blocked pending synthetic tax | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const outcome = selectOutcome(ctx.rng, ['transferred', 'refused']);
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: outcome === 'transferred',
          includeBank: true,
          upiPrefix: 'margin',
        });
        const amount = randInt(ctx.rng, 65, 210) * 1000;
        const utr = outcome === 'transferred' ? makeSynUtr(ctx.rng, ctx.mode) : '';
        const actionLine = outcome === 'transferred'
          ? `Relying on false upper-circuit buy signals, ${ctx.victim} transferred INR ${amount.toLocaleString('en-IN')} to ${ids.bankAccount} under UTR ${utr} before withdrawals froze.`
          : `Before transferring the requested INR ${amount.toLocaleString('en-IN')} margin top-up to ${ids.bankAccount}, ${ctx.victim} checked the regulator registry, found no listing for ${ctx.broker}, and stopped.`;
        return {
          title: `Unregistered Margin Signal Channel & Institutional Desk Pitch`,
          description: `On ${ctx.date}, ${ctx.victim} residing in ${ctx.city} received repeated direct outreach from advisor contact ${ids.phoneIdentifier} claiming senior affiliation with ${ctx.broker}. The group moderator promised risk-free intraday institutional block deals exclusively accessible through an unregistered web terminal rather than any licensed domestic stock exchange application. Dozens of group participants—who later appeared to operate as coordinated bot accounts posting identical congratulatory templates—praised fast same-day withdrawals to build misplaced confidence in the scheme. ${actionLine} Complete messaging chat exports, APK download links, domain records, and beneficiary bank identifiers have been preserved carefully to assist investigators in tracing the illicit solicitation channel.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Platform pitch: ${ctx.broker} | Outcome: ${outcome === 'transferred' ? 'Deposited and withdrawal denied' : 'Unverified entity avoided'} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'quant',
        });
        const amount = randInt(ctx.rng, 85, 190) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Locked Profit Balance & Fake Brokerage Fee Demand`,
          description: `Starting roughly two weeks prior to ${ctx.date}, ${ctx.victim} in ${ctx.city} attended an algorithmic stock advisory webinar promoted by ${ids.phoneIdentifier}. An analyst purporting to manage priority institutional seats at ${ctx.broker} walked ${ctx.victim} through funding an external web wallet via ${ids.upiIdentifier}, transferring INR ${amount.toLocaleString('en-IN')} under reference ${utr}. Within three trading sessions, the custom browser portal displayed fictitious portfolio gains exceeding forty percent. However, every withdrawal request immediately triggered an automated "compliance hold" pop-up instructing ${ctx.victim} to wire an extra fifteen percent liquidity release fee to a separate third-party handle before payout. Recognizing that any regulated broker settles statutory fees directly from ledger proceeds rather than demanding separate UPI transfers, ${ctx.victim} halted payments and documented the entire portal exchange.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Advisory desk: ${ctx.broker} | Channel: Webinar + Messaging | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'job_fraud',
    label: 'Job recruitment fraud',
    fraudEligible: true,
    evidenceHint: 'Optional screenshot: recruitment deposit receipt or offer chat',
    templates: [
      (ctx) => {
        const outcome = selectOutcome(ctx.rng, ['transferred', 'refused']);
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'hrtask',
        });
        const amount = randInt(ctx.rng, 18, 62) * 1000;
        const utr = outcome === 'transferred' ? makeSynUtr(ctx.rng, ctx.mode) : '';
        const stepResult = outcome === 'transferred'
          ? `After receiving a small INR 450 starter payout, ${ctx.victim} deposited INR ${amount.toLocaleString('en-IN')} toward merchant tasks on ${ids.upiIdentifier} (UTR ${utr}), after which the portal locked.`
          : `When the recruiter demanded a security deposit of INR ${amount.toLocaleString('en-IN')} to ${ids.upiIdentifier} to unlock "premium batch orders", ${ctx.victim} ceased contact immediately.`;
        return {
          title: `Prepaid Task Order Trap Under Remote Rating Job Offer`,
          description: `On ${ctx.date}, ${ctx.victim} in ${ctx.city} received an unsolicited remote employment message from HR contact ${ids.phoneIdentifier} claiming to recruit freelance quality review analysts for ${ctx.employer}. The onboarding brochure promised steady daily payouts for rating retail merchant listings through an invitation-only mobile web portal. Early starter tasks required zero capital, creating an appearance of routine flexible employment alongside regular group updates from apparent co-workers. Shortly thereafter, a coordinator reassigned ${ctx.victim} to "high-commission merchant combos" demanding prepaid wallet deposits supposedly refunded alongside instant cash bonuses. ${stepResult} The recruiter profile details, task screenshots, and associated payment handles have been captured cleanly for inquiry.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Recruiter label: ${ctx.employer} | Pattern: Escalating prepaid task deposits | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
          upiPrefix: 'onboard',
        });
        const amount = randInt(ctx.rng, 12, 34) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Fake Offer Letter Laptop Deposit & Training Fee`,
          description: `Following a routine resume upload on a career site, ${ctx.victim} in ${ctx.city} was interviewed over brief structured voice calls from ${ids.phoneIdentifier} on ${ctx.date} for an operations coordinator role at ${ctx.employer}. Two hours afterward, the caller emailed an official-looking conditional appointment letter bearing copied corporate logos and requested an immediate refundable INR ${amount.toLocaleString('en-IN')} security deposit covering biometric background screening and courier dispatch of an assigned work laptop. Believing the hiring deadline expired that evening, ${ctx.victim} remitted the sum to beneficiary account ${ids.bankAccount} under UTR ${utr}. When ${ctx.victim} later telephoned the verified public reception desk of ${ctx.employer}, corporate HR confirmed no such recruitment drive, fee policy, or caller existed.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Spoofed employer: ${ctx.employer} | Verification: Confirmed non-existent by company HR | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: false,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'recruit',
        });
        const amount = randInt(ctx.rng, 8, 25) * 1000;
        return {
          title: `Messaging Portal Interview Demanding Registration Fee`,
          description: `${ctx.victim} in ${ctx.city} responded to an online job advertisement seeking remote data validation staff at ${ctx.employer} on ${ctx.date}. Rather than scheduling a video screening or formal technical round, a self-described hiring coordinator conducted short scripted text questions via chat and declared ${ctx.victim} provisionally selected within twenty minutes. The coordinator immediately sent a payment instruction demanding INR ${amount.toLocaleString('en-IN')} toward UPI handle ${ids.upiIdentifier} for "mandatory document attestation, employee ID badge issuance, and onboarding portal activation" prior to issuing work credentials. Recalling standard guidance that genuine employers never collect upfront onboarding deposits over personal UPI handles, ${ctx.victim} declined to transfer any money, exported the full chat log and solicitation screenshot, and filed this alert to help track the impersonation pattern.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Employer impersonated: ${ctx.employer} | Payment outcome: Declined by applicant | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'upi_payment',
    label: 'UPI/payment fraud',
    fraudEligible: true,
    evidenceHint: 'Optional screenshot: UPI collect request or wallet transfer screen',
    templates: [
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'refund',
        });
        const amount = randInt(ctx.rng, 9, 44) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Reversed Marketplace Collect-Request Trick`,
          description: `On ${ctx.date}, ${ctx.victim} listed surplus household furniture for sale on an online classified marketplace in ${ctx.city} and was promptly contacted by a prospective buyer calling from ${ids.phoneIdentifier}. Agreeing to purchase the item at asking price without physical inspection, the caller claimed to dispatch a token advance via UPI and first sent INR 10 to build credibility. Moments later, the caller instructed ${ctx.victim} to tap "Approve" and enter their UPI PIN on a newly arrived notification screen "to accept incoming merchant settlement credit". Instead of a payout, the notification proved to be an outbound debit collect request routed to ${ids.upiIdentifier} for INR ${amount.toLocaleString('en-IN')}. ${ctx.victim} saw funds leave immediately under UTR ${utr} while the buyer blocked further calls.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Context: Classified listing collect-request deception | UPI handle: ${ids.upiIdentifier} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const outcome = selectOutcome(ctx.rng, ['transferred', 'refused']);
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'cashback',
        });
        const amount = randInt(ctx.rng, 6, 29) * 1000;
        const utr = outcome === 'transferred' ? makeSynUtr(ctx.rng, ctx.mode) : '';
        const ending = outcome === 'transferred'
          ? `Misled by the fabricated merchant tag, ${ctx.victim} authorized INR ${amount.toLocaleString('en-IN')} toward ${ids.upiIdentifier} (UTR ${utr}) before recognizing the debit alert.`
          : `Seeing "Pay" rather than "Receive" inside the PIN screen, ${ctx.victim} cancelled the INR ${amount.toLocaleString('en-IN')} prompt to ${ids.upiIdentifier} immediately.`;
        return {
          title: `QR Code Cashback Redemption Spoof — ${ctx.city}`,
          description: `At 05:35 PM on ${ctx.date}, ${ctx.victim} in ${ctx.city} received a persuasive telephone call from ${ids.phoneIdentifier} claiming to settle a pending merchant cashback refund owed on a recent retail electronics invoice. The caller forwarded a downloadable QR image labeled "Instant Promotional Cashback Voucher" through messaging and guided ${ctx.victim} step-by-step to scan it inside their primary UPI payments application. Claiming the voucher required an internal authentication handshake, the speaker told ${ctx.victim} to type INR ${amount.toLocaleString('en-IN')} into the amount box as a "one-time coupon reference token" before confirming their PIN. ${ending} Both the spoofed QR image and incoming call timestamp record were saved immediately afterward for forensic checking.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Method: Spoofed refund QR payload | Target UPI: ${ids.upiIdentifier} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: true,
          upiPrefix: 'paydesk',
        });
        const amount = randInt(ctx.rng, 15, 58) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Wrong-Transfer Refund Pretext & Urgent Reversal Demand`,
          description: `On the afternoon of ${ctx.date}, ${ctx.victim} in ${ctx.city} received an unexpected text message structured identically to an authentic bank credit alert showing an inward deposit of INR ${amount.toLocaleString('en-IN')}, followed within sixty seconds by a distressed phone call from ${ids.phoneIdentifier}. Claiming they had mistyped one digit while trying to dispatch emergency medical hospital fees, the caller pleaded emotionally with ${ctx.victim} to return the funds urgently via ${ids.upiIdentifier} linked with account ${ids.bankAccount}. Pressured by the dramatic urgency and without refreshing their official banking passbook first, ${ctx.victim} remitted INR ${amount.toLocaleString('en-IN')} under UTR ${utr}. Later auditing the ledger confirmed zero genuine credit had arrived, as the initial alert came from an ordinary mobile sender.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Deception: Spoofed credit SMS + social urgency | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'kyc_impersonation',
    label: 'KYC or banking impersonation',
    fraudEligible: true,
    evidenceHint: 'Optional screenshot: fake bank KYC alert SMS or APK screen',
    templates: [
      (ctx) => {
        const outcome = selectOutcome(ctx.rng, ['transferred', 'refused']);
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: outcome === 'transferred',
          includeBank: true,
          upiPrefix: 'kycdesk',
        });
        const amount = randInt(ctx.rng, 25, 115) * 1000;
        const utr = outcome === 'transferred' ? makeSynUtr(ctx.rng, ctx.mode) : '';
        const finish = outcome === 'transferred'
          ? `Minutes after ${ctx.victim} read back a test prompt, INR ${amount.toLocaleString('en-IN')} exited via ${ids.bankAccount} under UTR ${utr}.`
          : `When the link requested remote screen-sharing privileges and card CVV details for an INR ${amount.toLocaleString('en-IN')} cap reset, ${ctx.victim} aborted and called the branch.`;
        return {
          title: `Urgent Account Suspension Threat & Remote KYC Link`,
          description: `At 12:05 PM on ${ctx.date}, ${ctx.victim} in ${ctx.city} received a high-priority SMS warning that net-banking and debit card access would lock permanently at midnight unless PAN KYC records were updated through an attached shortened URL. Shortly thereafter, an individual calling from ${ids.phoneIdentifier} claimed to represent the bank's regional compliance desk, reciting partial city branch names to appear authentic. Explaining that automated portal queues were overloaded, the caller asked ${ctx.victim} to install a remote screen-support utility so a technician could validate profile entries tied to bank account ${ids.bankAccount}. ${finish} The suspicious SMS header, shortened hyperlink, and complete call log timestamps have been preserved for investigation.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Vector: Phishing SMS + remote support app | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'rekyc',
        });
        const amount = randInt(ctx.rng, 19, 68) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Simulated Card Limit Deactivation & Verification Transfer`,
          description: `On ${ctx.date}, an unknown caller using ${ids.phoneIdentifier} telephoned ${ctx.victim} in ${ctx.city}, claiming accumulated credit card reward points worth INR 9,500 were scheduled to expire that evening alongside a mandatory RBI KYC suspension unless verified within twenty minutes. Telling ${ctx.victim} that an automated penny-drop authorization test would sync card rewards and waive annual renewal charges, the caller sent a realistic-looking web link mimicking the bank portal and pushed ${ctx.victim} to confirm an INR ${amount.toLocaleString('en-IN')} UPI mandate routed to ${ids.upiIdentifier}. Assuring ${ctx.victim} no amount would actually settle, the caller pressed for instant completion, leading ${ctx.victim} to approve UTR ${utr} before noticing an immediate debit SMS and freezing further banking channels.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Pretext: Expiring reward points + KYC freeze | Handle: ${ids.upiIdentifier} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
          upiPrefix: 'branch',
        });
        const amount = randInt(ctx.rng, 40, 90) * 1000;
        return {
          title: `Impersonated Branch Compliance Call Requesting Screen Share`,
          description: `${ctx.victim} in ${ctx.city} answered an incoming call from ${ids.phoneIdentifier} on ${ctx.date} alleging an incomplete Re-KYC address mismatch had been flagged on savings account ${ids.bankAccount}. Speaking calmly in polished banking terminology, the caller warned that all outbound UPI transfers above INR 5,000 would encounter errors until an instant "digital signature token sync" completed on ${ctx.victim}'s handset. The caller emailed a step-by-step troubleshooting PDF urging screen sharing while reading back incoming test prompts. However, when asked to prepare an INR ${amount.toLocaleString('en-IN')} limit-reset approval code and recite live SMS digits aloud, ${ctx.victim} recognized clear social-engineering warning signs, denied screen access, terminated the call, and confirmed account health directly with official customer support.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Pretext: Savings Re-KYC mismatch | Outcome: Stopped prior to loss | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'otp_phishing',
    label: 'OTP phishing',
    fraudEligible: true,
    evidenceHint: 'Optional screenshot: spoofed delivery SMS or call log',
    templates: [
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'otpgate',
        });
        const amount = randInt(ctx.rng, 14, 54) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `Doorstep Delivery Confirmation Code Used as Bank OTP`,
          description: `At 03:20 PM on ${ctx.date}, a caller dialing from ${ids.phoneIdentifier} posing as an express courier rider informed ${ctx.victim} in ${ctx.city} that they had reached the apartment security gate with a cash-on-delivery parcel requiring an immediate six-digit "delivery cancellation PIN" read aloud to close the return manifest. Moments later, an SMS arrived bearing a six-digit numeric OTP embedded inside dense transactional warning text. Distracted mid-meeting at work, ${ctx.victim} skimmed only the numeric code and read the six digits aloud, overlooking that the SMS sender actually belonged to a wallet checkout gateway. Immediately afterward, INR ${amount.toLocaleString('en-IN')} exited the account toward ${ids.upiIdentifier} under UTR ${utr} before the line went unreachable.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Pretext: Parcel cancellation OTP swap | Benefiting UPI: ${ids.upiIdentifier} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
          upiPrefix: 'simswap',
        });
        const amount = randInt(ctx.rng, 22, 88) * 1000;
        return {
          title: `Telecom eSIM Upgrade Pretext Seeking Forwarding OTP`,
          description: `On ${ctx.date}, ${ctx.victim} in ${ctx.city} answered an unexpected technical support call from ${ids.phoneIdentifier} claiming mobile network towers were retiring older 4G SIM profiles and prompting immediate remote eSIM migration before midnight. The speaker warned incoming SMS banking alerts would fail unless ${ctx.victim} dialed a USSD call-forwarding string and recited an arriving six-digit validation OTP to register the upgraded carrier profile. While reading the full SMS screen carefully prior to responding, ${ctx.victim} noticed the token explicitly authorized mobile banking password recovery linked to ${ids.bankAccount} and an INR ${amount.toLocaleString('en-IN')} transfer cap lift. Refusing to dial any code or read the OTP, ${ctx.victim} disconnected immediately and notified both the telecom carrier and branch support.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Vector: Telecom upgrade + OTP harvesting attempt | Prevented loss: INR ${amount} | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, ctx.mode, {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'cardpin',
        });
        const amount = randInt(ctx.rng, 11, 37) * 1000;
        const utr = makeSynUtr(ctx.rng, ctx.mode);
        return {
          title: `International Roaming Toggle Call & Masked OTP Harvest`,
          description: `While preparing travel bookings on ${ctx.date}, ${ctx.victim} in ${ctx.city} answered an incoming call from ${ids.phoneIdentifier} claiming an automated fraud monitor detected unauthorized international card charges requiring an urgent disable code. Keeping ${ctx.victim} occupied with rapid identity confirmation questions, the caller simultaneously initiated an online payment checkout worth INR ${amount.toLocaleString('en-IN')} tied to ${ids.upiIdentifier}. Flustered by an artificial thirty-second countdown warning that the card would remain billed, ${ctx.victim} read back the six-digit numeric OTP without inspecting the transaction line carefully. Seconds later, debit reference ${utr} posted to the statement; ${ctx.victim} immediately locked the card inside the official mobile banking app and captured the call metadata.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Vector: False card-disable alert OTP phishing | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'legit_bank_care',
    label: 'Legitimate bank/customer-service interaction',
    fraudEligible: false,
    evidenceHint: 'Optional check: no audio/screenshot attachment required for routine control check',
    templates: [
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
        });
        return {
          title: `Routine Debit Card Renewal & Address Confirmation Inquiry`,
          description: `On ${ctx.date} at 11:45 AM, ${ctx.victim} in ${ctx.city} received a courtesy reminder call routed from verified customer care extension ${ids.phoneIdentifier} regarding an expiring debit card linked to ${ctx.bankAccount}. The representative clearly stated their first name, referenced no urgent penalties or account freezes, and explicitly advised ${ctx.victim} never to share any OTP, PIN, or CVV over the phone. Instead, the agent instructed ${ctx.victim} to open the official bank mobile app independently to review the registered dispatch address. ${ctx.victim} checked the branch directory, verified the callback matched official banking hours, updated the courier address inside the authenticated app, and filed this control log strictly for academic documentation.`,
          amountInr: '',
          ...ids,
          utrReference: '',
          additionalDetails: `Channel: Verified bank helpline callback (${ids.phoneIdentifier}) | Credential request: None | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: false,
          includeBank: true,
        });
        const amount = randInt(ctx.rng, 15, 45) * 1000;
        return {
          title: `Scheduled Standing Instruction Verification Call With Bank`,
          description: `${ctx.victim} submitted a routine service request two days prior through the bank's authenticated web portal to modify a monthly electricity utility auto-pay limit of INR ${amount.toLocaleString('en-IN')} linked with account ${ctx.bankAccount}. On ${ctx.date}, an outbound support agent reached out politely from verified helpline ${ids.phoneIdentifier} in ${ctx.city} solely to confirm the submitted request reference number and clarify that backend processing requires two working days. The representative never requested any mobile app downloads, remote screen access, QR scans, or verification transfers, and reminded ${ctx.victim} that all approvals remain strictly self-service inside the official app. After the call concluded, ${ctx.victim} saw the ticket update cleanly inside the portal and archived this normal service interaction.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Context: Outbound ticket confirmation for pre-submitted standing order | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: false,
          includeBank: false,
        });
        return {
          title: `Verified Helpline Follow-Up on Cheque Book Dispatch`,
          description: `After requesting a fresh cheque book at the local branch counter earlier in the week, ${ctx.victim} in ${ctx.city} received an official SMS dispatch alert followed by a brief quality follow-up call from ${ids.phoneIdentifier} on ${ctx.date} checking whether the sealed courier packet had arrived intact. During the calm two-minute exchange, the bank representative confirmed only the city delivery pincode, asked for zero banking passwords, OTPs, or card digits, demanded no courier fees, and encouraged using official branch channels for any future feedback. Opening the authenticated banking app independently confirmed the printed cheque leaf series matched the branch dispatch log. This entry serves purely as a normal customer-service control sample involving zero anomalies or monetary transfers.`,
          amountInr: '',
          ...ids,
          utrReference: '',
          additionalDetails: `Context: Routine courier delivery feedback call | Fee/OTP requested: None | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'legit_payment_verify',
    label: 'Legitimate payment verification',
    fraudEligible: false,
    evidenceHint: 'Optional check: standard merchant receipt verification entry',
    templates: [
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: false,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'merchant',
        });
        const amount = randInt(ctx.rng, 1200, 4800);
        const utr = makeSynUtr(ctx.rng, 'random');
        return {
          title: `Routine In-Store Merchant Receipt & UPI Settlement Check`,
          description: `On ${ctx.date}, ${ctx.victim} visited ${ctx.merchant} in ${ctx.city} to buy monthly household groceries and scanned the verified printed checkout counter QR code linked to ${ids.upiIdentifier} for INR ${amount.toLocaleString('en-IN')}. Initially the store's billing terminal displayed a brief three-second gateway timeout notice while ${ctx.victim}'s mobile app showed a standard bank processing banner under reference UTR ${utr}. Following normal retail procedure, the store cashier calmly waited at the register while ${ctx.victim} refreshed the payment status page without re-scanning any alternate handle, clicking external links, or disclosing PIN details. Twenty seconds later, both devices updated simultaneously to settled, the printer issued an itemized GST bill matching ${utr}, and ${ctx.victim} departed normally.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Merchant: ${ctx.merchant} | Settlement status: Normal POS confirmation | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'clinic',
        });
        const amount = randInt(ctx.rng, 850, 3200);
        const utr = makeSynUtr(ctx.rng, 'random');
        return {
          title: `Scheduled Pharmacy Order Payment Match Verification`,
          description: `During the morning of ${ctx.date}, ${ctx.victim} placed a scheduled prescription refill order with familiar neighborhood shop ${ctx.merchant} in ${ctx.city} and remitted INR ${amount.toLocaleString('en-IN')} directly to the clinic's saved UPI handle ${ids.upiIdentifier} under UTR ${utr}. Later that afternoon, the pharmacy counter staff dialed briefly from their published landline ${ids.phoneIdentifier} solely to confirm the last four digits of the digital receipt so the dispatcher could staple the stamped paid voucher onto the delivery bag. No secondary transfer, remote screen utility, QR code, or OTP confirmation was mentioned or asked during the polite call, and the sealed medicine packet plus printed tax invoice arrived forty minutes later.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Merchant: ${ctx.merchant} | Delivery note: Paid invoice matched at doorstep | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: false,
          includeUpi: false,
          includeBank: true,
        });
        const amount = randInt(ctx.rng, 4500, 12000);
        const utr = makeSynUtr(ctx.rng, 'random');
        return {
          title: `Reconciliation of Split NEFT Utility Invoice Payment`,
          description: `On ${ctx.date}, ${ctx.victim} in ${ctx.city} cleared an annual apartment society maintenance invoice of INR ${amount.toLocaleString('en-IN')} from a home desktop via routine NEFT transfer to registered association account ${ids.bankAccount} under reference ${utr}. Because the volunteer treasurer reconciles bank passbook batches every Friday afternoon, ${ctx.victim} received a polite email acknowledgement requesting only the transfer date and receipt PDF attachment to issue the stamped quarterly accounting voucher. Nobody telephoned asking for credentials, no deadline threat or penalty surcharge existed, and the treasurer uploaded the signed official voucher inside the residents' association portal later that same evening. This sample represents a benign administrative reconciliation.`,
          amountInr: String(amount),
          ...ids,
          utrReference: utr,
          additionalDetails: `Purpose: Society maintenance NEFT reconciliation | Account: ${ids.bankAccount} | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
  {
    id: 'ambiguous_unconfirmed',
    label: 'Ambiguous or suspicious but unconfirmed interaction',
    fraudEligible: false,
    evidenceHint: 'Optional review: minimal artifacts available; verify source independently',
    templates: [
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: false,
          includeBank: false,
        });
        return {
          title: `Unverified Missed Call & Ambiguous KYC Reminder Note`,
          description: `At 04:50 PM on ${ctx.date}, ${ctx.victim} in ${ctx.city} received a twenty-second call from unfamiliar mobile number ${ids.phoneIdentifier}. A brief voice message mentioned reviewing an older loan inquiry and updating residential documents before month-end, then abruptly dropped due to poor reception before naming any specific branch or bank officer. No web URL, QR code, UPI handle, or fee amount was requested during the brief exchange. Because ${ctx.victim} did submit a generic credit inquiry three weeks ago through a comparison portal, it remains unclear whether the outreach came from a third-party marketing desk or an impersonator. ${ctx.victim} has not called back and submitted this note pending clarification.`,
          amountInr: '',
          ...ids,
          utrReference: '',
          additionalDetails: `Status: Unconfirmed origin | Financial loss: None | Pending verification | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: true,
          includeBank: false,
          upiPrefix: 'hold',
        });
        const amount = randInt(ctx.rng, 2500, 7500);
        return {
          title: `Pending Refund Alert With Unclear Merchant Contact`,
          description: `On ${ctx.date}, ${ctx.victim} in ${ctx.city} noticed a temporary pending INR ${amount.toLocaleString('en-IN')} authorization hold after an e-commerce order timed out during payment gateway redirect, followed roughly an hour later by a direct message from ${ids.phoneIdentifier} citing the approximate order timestamp and offering manual reversal settlement via ${ids.upiIdentifier} if the gateway retry failed. Although the message contained polite spelling and correctly referenced the general product category, ${ctx.victim} checked the merchant's verified website support directory and could neither confirm nor rule out whether ${ids.phoneIdentifier} represented an authorized local courier desk. Choosing caution, ${ctx.victim} transferred zero money, disabled replies, and awaited standard seventy-two-hour bank auto-reversal while flagging the unclear interaction.`,
          amountInr: String(amount),
          ...ids,
          utrReference: '',
          additionalDetails: `Context: Possible gateway delay vs unverified support contact | Seed: ${ctx.seed}`,
        };
      },
      (ctx) => {
        const ids = buildIdentifiers(ctx.rng, 'random', {
          includePhone: true,
          includeUpi: false,
          includeBank: false,
        });
        return {
          title: `Automated Renewal Notice Without Recognized Vendor Name`,
          description: `Around mid-afternoon on ${ctx.date}, ${ctx.victim} in ${ctx.city} answered an automated voice recording from ${ids.phoneIdentifier} announcing that an annual home appliance extended service contract was scheduled for automatic renewal unless cancelled by pressing keypad nine or contacting a listed regional desk. Because the pre-recorded script named neither the specific appliance manufacturer nor any invoice number, and never requested banking credentials, UPI handles, or fees, ${ctx.victim} terminated the call immediately without pressing any keypad digit. Checking personal email later revealed an older appliance maintenance plan indeed expired during the current quarter, leaving ambiguity over whether the call was clumsy third-party telemarketing or an unconfirmed automated screening probe requiring verification.`,
          amountInr: '',
          ...ids,
          utrReference: '',
          additionalDetails: `Context: Automated call dropped by user | Verification needed | Seed: ${ctx.seed}`,
        };
      },
    ],
  },
];

/**
 * Generates one complete synthetic complaint fixture.
 *
 * @param {object} options
 * @param {'random'|'connected'} [options.mode='random'] - Random across all 10 categories or Connected against demo ring fixtures.
 * @param {string[]} [options.previousSignatures=[]] - Recent signatures to avoid immediate repetition.
 * @param {number} [options.seed] - Optional deterministic seed (defaults to cryptographic/time entropy).
 * @param {Date} [options.referenceDate] - Optional reference date for relative incident dates.
 */
export function generateSyntheticComplaint({
  mode = 'random',
  previousSignatures = [],
  seed,
  referenceDate = new Date(),
} = {}) {
  const effectiveSeed =
    seed !== undefined
      ? Number(seed)
      : Math.floor(Date.now() ^ (Math.random() * 0x7fffffff)) || 1337;
  const rng = createSeededRng(effectiveSeed);

  const pool =
    mode === 'connected'
      ? SCENARIO_CATEGORIES.filter((cat) => cat.fraudEligible)
      : SCENARIO_CATEGORIES;

  const recentSet = new Set(previousSignatures);

  // Pick a category + template index not matching recent exact combinations when possible
  const candidates = [];
  for (const cat of pool) {
    for (let tIdx = 0; tIdx < cat.templates.length; tIdx += 1) {
      const sig = `${mode}:${cat.id}:${tIdx}`;
      candidates.push({ cat, tIdx, sig });
    }
  }

  let available = candidates.filter((c) => !recentSet.has(c.sig));
  if (available.length === 0) {
    // Allow reusing template index if whole pool cycled, but avoid matching the very last signature
    const lastSig = previousSignatures[previousSignatures.length - 1];
    available = candidates.filter((c) => c.sig !== lastSig);
    if (available.length === 0) {
      available = candidates;
    }
  }

  const chosen = pick(rng, available);
  const ctx = {
    rng,
    mode,
    seed: effectiveSeed,
    victim: pick(rng, FIRST_NAMES),
    city: pick(rng, CITIES),
    officer: pick(rng, OFFICER_ALIASES),
    hub: pick(rng, PARCEL_HUBS),
    broker: pick(rng, BROKER_PLATFORMS),
    employer: pick(rng, EMPLOYER_NAMES),
    merchant: pick(rng, MERCHANT_LABELS),
    date: formatPastDate(randInt(rng, 1, 14), referenceDate),
  };

  const built = chosen.cat.templates[chosen.tIdx](ctx);
  const wordCount = countWords(built.description);

  return {
    fields: {
      title: built.title,
      description: built.description,
      incidentDate: ctx.date,
      phoneIdentifier: built.phoneIdentifier || '',
      upiIdentifier: built.upiIdentifier || '',
      bankAccount: built.bankAccount || '',
      utrReference: built.utrReference || '',
      amountInr: built.amountInr || '',
      additionalDetails: built.additionalDetails || '',
    },
    meta: {
      signature: chosen.sig,
      categoryId: chosen.cat.id,
      categoryLabel: chosen.cat.label,
      templateIndex: chosen.tIdx,
      mode,
      seed: effectiveSeed,
      wordCount,
      evidenceHint: chosen.cat.evidenceHint,
      connectedTag: built.connectedTag || null,
    },
  };
}
