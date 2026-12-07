import assert from 'node:assert/strict';
import test from 'node:test';
import {
  CONNECTED_DEMO_FIXTURES,
  SCENARIO_CATEGORIES,
  countWords,
  createSeededRng,
  generateSyntheticComplaint,
  isTestAutofillEnabled,
} from './syntheticComplaintGenerator.js';

test('contains all 10 required scenario categories with 3 templates each', () => {
  assert.equal(SCENARIO_CATEGORIES.length, 10);
  const expectedIds = [
    'digital_arrest',
    'customs_courier',
    'investment_sebi',
    'job_fraud',
    'upi_payment',
    'kyc_impersonation',
    'otp_phishing',
    'legit_bank_care',
    'legit_payment_verify',
    'ambiguous_unconfirmed',
  ];
  assert.deepEqual(
    SCENARIO_CATEGORIES.map((c) => c.id),
    expectedIds
  );
  for (const cat of SCENARIO_CATEGORIES) {
    assert.equal(cat.templates.length, 3, `${cat.id} must have 3 templates`);
  }
});

test('all 30 templates produce 100-180 word descriptions across multiple seeds and outcomes', () => {
  const refDate = new Date('2026-12-07T12:00:00Z');
  for (const cat of SCENARIO_CATEGORIES) {
    for (let tIdx = 0; tIdx < cat.templates.length; tIdx += 1) {
      for (let variant = 0; variant < 6; variant += 1) {
        const seed = 500 + tIdx * 17 + variant * 101;
        const rng = createSeededRng(seed);
        const built = cat.templates[tIdx]({
          rng,
          mode: 'random',
          seed,
          victim: 'Aarav',
          city: 'Bengaluru',
          officer: 'Inspector Deshmukh',
          hub: 'Mumbai Air Cargo Terminal',
          broker: 'ApexQuant Institutional Desk',
          employer: 'Northstar Digital Ops',
          merchant: 'GreenGrocer Fresh Mart',
          date: '2026-12-04',
        });
        const words = countWords(built.description);
        assert.ok(
          words >= 100 && words <= 180,
          `${cat.id} template ${tIdx} (seed ${seed}) word count=${words} expected 100..180`
        );
        assert.ok(built.title.length >= 15, `${cat.id} title too short`);
        assert.match(built.additionalDetails, /Seed:/);
        assert.doesNotMatch(
          built.additionalDetails.toLowerCase(),
          /\b(ground truth|expected label|tier:|fraud_tier)\b/,
          `${cat.id} additionalDetails leaked label hint`
        );
        if (built.utrReference) {
          assert.match(built.utrReference, /^SYNUTR\d+$/);
          assert.ok(
            built.description.includes(built.utrReference),
            `${cat.id} template ${tIdx} UTR must appear consistently inside narrative`
          );
        }
        if (!built.upiIdentifier) {
          assert.doesNotMatch(built.description, /syn\.\w+@/);
        }
      }
    }
  }

  // Also test generateSyntheticComplaint date window against refDate
  const gen = generateSyntheticComplaint({ mode: 'random', seed: 9123, referenceDate: refDate });
  assert.match(gen.fields.incidentDate, /^\d{4}-\d{2}-\d{2}$/);
  const diffDays = Math.round(
    (refDate.getTime() - new Date(`${gen.fields.incidentDate}T12:00:00Z`).getTime()) / 86400000
  );
  assert.ok(diffDays >= 1 && diffDays <= 14, `incidentDate diffDays=${diffDays} outside 1..14`);
});

test('repeated generations in Random Case avoid duplicate consecutive signatures', () => {
  const history = [];
  const descriptions = new Set();
  for (let i = 0; i < 20; i += 1) {
    const sample = generateSyntheticComplaint({
      mode: 'random',
      previousSignatures: history,
      seed: 1000 + i * 31,
    });
    assert.ok(!history.includes(sample.meta.signature), `repeated signature on iteration ${i}`);
    history.push(sample.meta.signature);
    descriptions.add(sample.fields.description);
  }
  assert.equal(descriptions.size, 20);
});

test('Connected Case mode injects designated synthetic demo ring identifiers in fraud scenarios', () => {
  const validRingUpi = new Set(CONNECTED_DEMO_FIXTURES.map((f) => f.upiIdentifier));
  const validRingPhone = new Set(CONNECTED_DEMO_FIXTURES.map((f) => f.phoneIdentifier));

  for (let i = 0; i < 12; i += 1) {
    const sample = generateSyntheticComplaint({ mode: 'connected', seed: 7700 + i * 19 });
    assert.ok(
      !sample.meta.categoryId.startsWith('legit_') && sample.meta.categoryId !== 'ambiguous_unconfirmed',
      `Connected Case must select fraud scenario, got ${sample.meta.categoryId}`
    );
    const hasPhoneMatch = validRingPhone.has(sample.fields.phoneIdentifier);
    const hasUpiMatch = validRingUpi.has(sample.fields.upiIdentifier);
    assert.ok(hasPhoneMatch || hasUpiMatch, 'Connected Case must inject designated demo fixture identifier');
  }
});

test('legitimate bank and payment cases exclude extortion, threats, or crime accusations', () => {
  for (const cat of SCENARIO_CATEGORIES.filter((c) => c.id.startsWith('legit_'))) {
    for (let tIdx = 0; tIdx < cat.templates.length; tIdx += 1) {
      const rng = createSeededRng(300 + tIdx);
      const built = cat.templates[tIdx]({
        rng,
        mode: 'random',
        seed: 300 + tIdx,
        victim: 'Meera',
        city: 'Pune',
        officer: 'Officer Kulkarni',
        hub: 'Delhi Foreign Post Office',
        broker: 'Crestline Capital Block Portal',
        employer: 'BluePeak Logistics Pvt Ltd',
        merchant: 'MetroBook Stationery',
        date: '2026-12-03',
      });
      assert.doesNotMatch(
        built.description.toLowerCase(),
        /\b(arrest|warrant|narcotics|contraband|extortion|fraudulent|scam|laundering|custody)\b/,
        `Legitimate template ${cat.id}#${tIdx} should contain zero coercion/fraud terms`
      );
      if (cat.id === 'legit_bank_care') {
        assert.equal(built.utrReference, '', 'legit_bank_care must leave UTR blank');
      }
    }
  }
});

test('environment gating enables autofill in dev or flagged demo builds and disables in standard prod', () => {
  assert.equal(isTestAutofillEnabled({ DEV: true }), true);
  assert.equal(isTestAutofillEnabled({ DEV: false, VITE_ENABLE_TEST_AUTOFILL: 'true' }), true);
  assert.equal(isTestAutofillEnabled({ DEV: false, VITE_ENABLE_TEST_AUTOFILL: 'false' }), false);
  assert.equal(isTestAutofillEnabled({ DEV: false }), false);
});
