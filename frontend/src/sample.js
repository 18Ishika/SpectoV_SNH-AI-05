// Built-in demo claim so you can show the product in one click.
const DOCS = {
  'policy.txt': `MOTOR INSURANCE POLICY
Section 2.1: Coverage applies only while the policy is active on the date of the incident.
Section 4.3: Claims above 10,000 must be supported by an independent repair estimate.
Section 7.2: No cover is provided for damage that occurs while the driver does not hold a valid licence.
Policy period: 01 January 2026 to 31 December 2026.
`,
  'claim_form.txt': `CLAIM FORM - submitted by Rohan Mehta
Date of accident: 5 March 2026.
I estimate the damage to my car at about 14,000.
I reported this claim 3 days after the accident.
I was driving myself and my licence is valid.
`,
  'police_report.txt': `POLICE REPORT No. 88/26
The collision took place on 3 March 2026 at a junction on Ring Road.
The other vehicle hit the rear of the insured car. The other driver admitted fault.
The insured driver produced a valid driving licence at the scene.
`,
  'repair_estimate.txt': `AUTO WORKS GARAGE - REPAIR ESTIMATE
Total repair cost for rear bumper, boot lid and tail lamps: 6,200.
Estimate issued independently of the claimant.
`,
}

export const SAMPLE_TITLE = 'Rear-end collision (sample)'

export const makeSampleFiles = () =>
  Object.entries(DOCS).map(([name, text]) => new File([text], name, { type: 'text/plain' }))
