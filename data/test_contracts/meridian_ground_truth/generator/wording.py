"""Treaty wording articles. Text only; rendered by build.py.
Each article: (title, [paragraphs]). Paragraph strings may contain <b>/<i> tags."""
from gt import *

L = LAYERS
hours_rows = HOURS

ARTICLES = [
("PARTIES AND BUSINESS COVERED", [
 "1.1 This Contract is made and entered into by and between "
 "<b>Meridian Marine &amp; Energy Insurance Company</b>, Houston, Texas, United States of America and "
 "<b>Meridian Marine &amp; Energy Insurance (UK) Limited</b>, London, United Kingdom, for their own account "
 "and/or as they may have subsidiary, associated and/or affiliated companies now existing or hereafter "
 "constituted, as their respective interests may appear (hereinafter jointly and severally referred to as "
 "the \"Reinsured\"), and the Reinsurers subscribing to the Security Details of this Contract (hereinafter "
 "referred to as the \"Reinsurers\").",
 "1.2 The Reinsurers agree to indemnify the Reinsured in respect of the Ultimate Net Loss which the Reinsured "
 "may sustain by reason of losses occurring during the period of this Contract under all Original Policies "
 "classified by the Reinsured as Marine and/or Energy business, written or renewed by the Reinsured's "
 "Marine &amp; Energy Division (including business accepted through the Reinsured's Lloyd's Coverholders and "
 "Managing General Agents approved by the Reinsured's Underwriting Committee), subject always to the terms, "
 "conditions, limits and exclusions contained herein.",
 "1.3 For the purposes of this Contract, business covered shall comprise the following classes, whether "
 "written on a direct, facultative or proportional treaty reinsurance assumed basis: (a) Hull and Machinery, "
 "including Increased Value, Disbursements, Freight, Mortgagees' Interest and Loss of Hire written in "
 "conjunction with hull covers; (b) Cargo and Specie, including Stock Throughput and Fine Art in transit, "
 "provided that Specie shall be limited to USD 10,000,000 any one Original Policy (100%); (c) Upstream "
 "Energy, being offshore and onshore exploration and production physical damage, Operators' Extra Expense "
 "and Control of Well (the latter limited to USD 25,000,000 any one Original Policy (100%)), Energy "
 "Construction and Loss of Production Income where written as part of a package with physical damage; "
 "(d) Builders' Risks in respect of vessels and offshore units; (e) Marine Liabilities, being Charterers' "
 "Liability, Ports and Terminals, Ship Repairers' and Stevedores' Liability, limited to USD 50,000,000 any one "
 "Original Policy (100%); and (f) Yachts and Pleasure Craft.",
]),
("COMMENCEMENT AND TERM", [
 "2.1 This Contract shall apply to losses occurring during the period commencing at 00:01 hours Local "
 "Standard Time on 1 January 2026 and ending at 24:00 hours Local Standard Time on 31 December 2026, both days "
 "inclusive. \"Local Standard Time\" shall mean local standard time at the place where the loss occurs.",
 "2.2 This Contract is written on a Losses Occurring During basis. Losses occurring during the period of this "
 "Contract shall be covered irrespective of the inception or expiry date of the Original Policies under which "
 "they arise, and losses occurring after expiry shall not be covered hereunder save as provided under the "
 "Extended Expiration Article.",
]),
("DEFINITIONS", [
 "In this Contract the following words and expressions shall have the meanings set out below. Words importing "
 "the singular include the plural and vice versa. Headings are for convenience only.",
 "3.1 <b>\"Original Policy\"</b> means any policy, binder, cover note, certificate, slip, contract of insurance "
 "or contract of reinsurance (other than this Contract) issued or accepted by the Reinsured and falling within "
 "the scope of the Business Covered Article.",
 "3.2 <b>\"Upstream Energy\"</b> means insurance of offshore and onshore oil and gas exploration, development "
 "and production risks, including fixed and floating production platforms, mobile offshore drilling units, "
 "FPSOs, subsea equipment and pipelines up to the first point of onshore delivery, together with associated "
 "Operators' Extra Expense, Control of Well and Loss of Production Income cover.",
 "3.3 <b>\"Named Windstorm\"</b> means any storm or storm system that has been declared by the US National "
 "Hurricane Center, the Japan Meteorological Agency or any equivalent recognised meteorological authority to be "
 "a hurricane, typhoon, cyclone, tropical storm or tropical depression, and has been assigned a name or number "
 "by such authority, including all events and perils (including but not limited to storm surge, flood and "
 "tornadoes) arising therefrom.",
 "3.4 <b>\"Gulf of Mexico Named Windstorm\"</b> means any Named Windstorm which causes loss to property or "
 "interests situated within, or in transit within, the Gulf of Mexico Area as defined in Schedule D attached "
 "hereto, irrespective of whether such Named Windstorm also causes loss outside the Gulf of Mexico Area.",
 "3.5 <b>\"Loss Adjustment Expenses\"</b> means costs and expenses incurred by the Reinsured in the "
 "investigation, adjustment, appraisal, defence, settlement or litigation of claims, including fees of "
 "independent adjusters, surveyors, average adjusters, experts and lawyers, but excluding the salaries, "
 "bonuses and office overheads of the Reinsured's permanent employees.",
 "3.6 <b>\"Declaratory Judgment Expenses\"</b> means legal costs and expenses incurred by the Reinsured in "
 "connection with a declaratory judgment action brought to determine the Reinsured's defence and/or "
 "indemnification obligations under an Original Policy.",
 "3.7 <b>\"Ultimate Net Loss\"</b> shall have the meaning set out in the Ultimate Net Loss Article.",
 "3.8 <b>\"Loss Occurrence\"</b> shall have the meaning set out in the Loss Occurrence Article.",
 "3.9 <b>\"Agreement Limit\"</b> means, for each Layer, the maximum amount recoverable by the Reinsured "
 "from Reinsurers in respect of all Loss Occurrences during the period of this Contract, as stated in the "
 "Risk Details.",
]),
("TERRITORIAL SCOPE", [
 "4.1 This Contract shall cover losses occurring anywhere in the world, including in transit, subject to "
 "the Exclusions Article and the Sanctions Article.",
 "4.2 Notwithstanding the foregoing, this Contract shall not cover Upstream Energy exploration and production "
 "risks situated north of latitude 70 degrees North, save for risks located in the Norwegian Continental Shelf "
 "south of latitude 72 degrees North which are written in accordance with the Reinsured's approved "
 "underwriting guidelines.",
]),
("EXCLUSIONS", [
 "This Contract does not cover any loss or liability accruing to the Reinsured directly or indirectly from or "
 "in respect of:",
 "5.1 War, invasion, acts of foreign enemies, hostilities or warlike operations (whether war be declared or "
 "not), civil war, rebellion, revolution, insurrection, military or usurped power or confiscation or "
 "nationalisation or requisition or destruction of or damage to property by or under the order of any "
 "government or public or local authority; <i>provided always that</i> this exclusion shall not apply to war and "
 "strikes risks on hull and cargo business written by the Reinsured under standard market war and strikes "
 "clauses (including the Institute War and Strikes Clauses Hulls - Time and Institute War Clauses (Cargo)) "
 "which are subject to automatic termination and notice of cancellation provisions of not more than seven "
 "days, other than in respect of vessels trading within any area designated as a Listed Area by the Joint War "
 "Committee at the time of loss.",
 "5.2 Nuclear energy risks, as defined in the Nuclear Incident Exclusion Clause - Physical Damage - "
 "Reinsurance and the Nuclear Incident Exclusion Clause - Liability - Reinsurance, which are deemed to be "
 "incorporated herein.",
 "5.3 Loss, damage, liability or expense directly or indirectly caused by or contributed to by or arising "
 "from ionising radiations or contamination by radioactivity, chemical, biological, bio-chemical or "
 "electromagnetic weapons, in accordance with the Institute Radioactive Contamination, Chemical, Biological, "
 "Bio-chemical and Electromagnetic Weapons Exclusion Clause (CL370), deemed incorporated herein.",
 "5.4 Loss, damage, liability or expense directly or indirectly caused by or contributed to by or arising "
 "from the use or operation, as a means for inflicting harm, of any computer, computer system, computer "
 "software programme, malicious code, computer virus or process or any other electronic system, in "
 "accordance with the Institute Cyber Attack Exclusion Clause (CL380), deemed incorporated herein. For the "
 "avoidance of doubt, this exclusion shall apply irrespective of whether the Original Policy contains a "
 "write-back of cover in respect of such risks.",
 "5.5 Any loss, cost or expense arising out of any Communicable Disease or the fear or threat (whether actual "
 "or perceived) of a Communicable Disease, including quarantine, detention or deviation costs, save that this "
 "exclusion shall not apply to physical loss of or damage to cargo caused by deterioration consequent upon "
 "delay due to quarantine where covered under the Original Policy.",
 "5.6 Protection and Indemnity risks written on a mutual or fixed premium basis, other than Charterers' "
 "Liability business within the scope of the Business Covered Article.",
 "5.7 Seepage, pollution and contamination, unless caused by a sudden, unintended and unexpected happening "
 "during the period of this Contract which is discovered within 72 hours of commencement and reported to the "
 "Reinsured within 30 days thereof; cost of removal of wreck and debris shall be covered only to the extent "
 "such costs are covered under the Original Policy and shall in any event be limited to 25% of the physical "
 "damage loss to the same vessel or unit.",
 "5.8 Financial guarantee, credit, political risk, surety, bonds and contract frustration business.",
 "5.9 Loss of Production Income and/or Business Interruption written on a stand-alone basis, or where the "
 "waiting period under the Original Policy is less than 30 days.",
 "5.10 Energy Construction risks where the original total contract value exceeds USD 1,500,000,000 (100%), "
 "and drilling operations in water depths greater than 3,000 metres, unless specifically agreed by the "
 "Reinsurers' slip leader.",
 "5.11 Liability for punitive or exemplary damages, save as provided under the Extra Contractual "
 "Obligations and Loss in Excess of Policy Limits Article.",
 "5.12 Insolvency Funds, Pools, Associations and Syndicates (other than business accepted from Lloyd's "
 "Syndicates as reinsurance), and Excess of Loss reinsurance assumed, other than Upstream Energy excess of "
 "loss assumed on a risk basis.",
 "5.13 Loss or damage to land-based property situated more than 25 kilometres inland from the nearest "
 "coastline, save for cargo in transit and onshore Upstream Energy facilities.",
 "5.14 Terrorism risks other than those written in conjunction with war and strikes cover permitted under "
 "Exclusion 5.1 above, and in any event Reinsurers shall not be liable for more than one limit in the annual "
 "aggregate per Layer for terrorism losses.",
 "5.15 Any business which would expose Reinsurers to any sanction, prohibition or restriction under United "
 "Nations resolutions or the trade or economic sanctions, laws or regulations of the European Union, United "
 "Kingdom or United States of America, in accordance with the Sanctions Article.",
 "Exclusions 5.6, 5.8, 5.9 and 5.12 shall not apply to the extent that the Reinsured is obliged to accept "
 "such business by any law or regulation, or where the Reinsured has accepted such business inadvertently and "
 "has given notice of cancellation at the earliest opportunity, in which event coverage shall continue for a "
 "maximum period of 30 days.",
]),
("RETENTION AND LIMIT", [
 "6.1 In respect of each Layer the Reinsured shall retain for its own account the Retention stated in the "
 "Risk Details, each and every Loss Occurrence, and the Reinsurers shall be liable for the amount by which "
 "the Ultimate Net Loss exceeds the Retention, subject to the Limit stated in the Risk Details each and every "
 "Loss Occurrence and to the Agreement Limit.",
 "6.2 The Reinsurers' participation in each Layer is expressed as a percentage of 100% of the Layer, and the "
 "Reinsured shall retain net for its own account and unreinsured the balance of each Layer not placed with "
 "Reinsurers, which balance shall not be reinsured by the Reinsured elsewhere save with the prior written "
 "consent of the Reinsurers' slip leader.",
 "6.3 The Retention under each Layer shall be the Retention and Limit of all Layers below it. Recoveries "
 "under any underlying Layer shall be disregarded for the purposes of determining the Retention of a higher "
 "Layer, it being understood that each Layer shall respond to the same Ultimate Net Loss.",
]),
("ANNUAL AGGREGATE DEDUCTIBLE", [
 "7.1 Where an Annual Aggregate Deductible is stated in the Risk Details in respect of any Layer, the "
 "Reinsured shall retain, in addition to the Retention, losses which would otherwise be recoverable under "
 "that Layer until the aggregate of such losses during the period of this Contract equals the Annual Aggregate "
 "Deductible. Thereafter the Reinsurers shall be liable for losses under that Layer in accordance with the "
 "terms of this Contract.",
 "7.2 Losses retained by the Reinsured within the Annual Aggregate Deductible shall not give rise to any "
 "reinstatement premium and shall not erode the Agreement Limit.",
]),
("REINSTATEMENT", [
 "8.1 In respect of each Layer, each amount so paid by the Reinsurers shall reduce the Limit by the amount "
 "paid, but the amount so exhausted shall be reinstated immediately from the time of the Loss Occurrence, "
 "subject to the number of reinstatements stated in the Risk Details for that Layer.",
 "8.2 For each amount so reinstated the Reinsured agrees to pay additional premium calculated at the "
 "percentage of the Reinsurers' premium for that Layer stated in the Risk Details, such additional premium "
 "being calculated pro rata as to the amount reinstated and pro rata as to the unexpired period of this "
 "Contract from the date of the Loss Occurrence to expiry.",
 "8.3 Reinstatement premium shall be calculated in the first instance on the Deposit Premium and shall be "
 "adjusted on the basis of the Adjusted Premium when the latter is determined. Reinstatement premium shall be "
 "payable at the same time as the loss settlement giving rise to it and the Reinsurers may deduct the same from "
 "any loss payment.",
 "8.4 Notwithstanding the foregoing, the liability of the Reinsurers shall never exceed the Agreement Limit "
 "for each Layer, and any special limitations stated in the Risk Details (including, without limitation, "
 "any annual aggregate limitation in respect of Gulf of Mexico Named Windstorm) shall apply.",
]),
("LOSS OCCURRENCE", [
 "9.1 The term \"Loss Occurrence\" shall mean all individual losses arising out of and directly occasioned by "
 "one catastrophe or one event. However, the duration and extent of any Loss Occurrence so defined shall be "
 "limited to the periods of consecutive hours set out below, and no individual loss from whatever insured "
 "peril which occurs outside these periods or areas shall be included in that Loss Occurrence:",
 "__HOURS_TABLE__",
 "9.2 The Reinsured may choose the date and time when any such period of consecutive hours commences, "
 "provided that it is not earlier than the date and time of the occurrence of the first recorded individual "
 "loss to the Reinsured arising out of that catastrophe, and no two periods of consecutive hours shall overlap. "
 "Where a catastrophe exceeds the stated duration, the Reinsured may divide it into two or more Loss "
 "Occurrences, each subject to a separate Retention and Limit.",
 "9.3 In respect of perils not subject to the periods of consecutive hours above, \"Loss Occurrence\" shall mean "
 "each and every loss and/or occurrence and/or casualty and/or series of losses arising out of one event, and: "
 "(a) in respect of Hull and Machinery and Builders' Risks, all losses arising from one accident involving one "
 "or more vessels or units, including collision liability; (b) in respect of Cargo and Specie, all losses "
 "arising from any one vessel, conveyance or location in any one voyage or storage period; and (c) in respect "
 "of Upstream Energy, all losses arising from one blowout, cratering, fire, explosion or other event at any "
 "one installation or field, including Control of Well and Operators' Extra Expense losses arising therefrom.",
 "9.4 Losses under more than one Original Policy and/or more than one class of business covered hereunder "
 "arising from the same Loss Occurrence may be aggregated for the purposes of this Contract.",
]),
("ULTIMATE NET LOSS", [
 "10.1 The term \"Ultimate Net Loss\" shall mean the sum actually paid by the Reinsured in settlement of "
 "losses or liability after making deductions for all recoveries, all salvages and all claims upon other "
 "reinsurances which inure to the benefit of the Reinsurers, whether collected or not, and shall include "
 "Loss Adjustment Expenses, Declaratory Judgment Expenses, interest on judgments and expenses of litigation, "
 "but shall exclude all salaries and office expenses of the Reinsured's permanent staff.",
 "10.2 Loss Adjustment Expenses and Declaratory Judgment Expenses shall be included within, and not in "
 "addition to, the Ultimate Net Loss, and shall accordingly be subject to the Retention and Limit.",
 "10.3 All salvages, recoveries or payments recovered or received subsequent to a loss settlement under this "
 "Contract shall be applied as if recovered or received prior to the said settlement, and all necessary "
 "adjustments shall be made by the parties hereto.",
 "10.4 Nothing in this Article shall be construed to mean that losses are not recoverable hereunder until the "
 "Ultimate Net Loss to the Reinsured has been ascertained.",
]),
("EXTRA CONTRACTUAL OBLIGATIONS AND LOSS IN EXCESS OF POLICY LIMITS", [
 "11.1 This Contract shall protect the Reinsured, within the limits hereof, in connection with the Ultimate "
 "Net Loss in respect of Extra Contractual Obligations and Loss in Excess of Policy Limits, to the extent of "
 "90% of such loss; the remaining 10% shall be retained by the Reinsured net and unreinsured.",
 "11.2 \"Extra Contractual Obligations\" means those liabilities not covered under any other provision of "
 "this Contract which arise from the handling of any claim on business covered hereunder, such liabilities "
 "arising because of, but not limited to, the failure of the Reinsured to settle within the policy limit, or "
 "by reason of alleged or actual negligence, fraud or bad faith in rejecting an offer of settlement or in the "
 "preparation of the defence or in the conduct of any action.",
 "11.3 \"Loss in Excess of Policy Limits\" means any amount for which the Reinsured would have been contractually "
 "liable to pay had it not been for the limit of the Original Policy, which the Reinsured is obliged to pay "
 "as a result of a judgment.",
 "11.4 The date on which any Extra Contractual Obligation or Loss in Excess of Policy Limits is incurred shall be "
 "deemed to be the date of the original loss, and such loss shall be added to the original loss and shall not "
 "be in addition to the Limit. This Article shall not apply where the loss has been incurred due to fraud by a "
 "member of the board of directors or a corporate officer of the Reinsured.",
]),
("INURING REINSURANCE AND NET RETAINED LINES", [
 "12.1 This Contract applies only to that portion of any Original Policy which the Reinsured retains net "
 "for its own account, and in calculating the amount of any loss hereunder and also in computing the amount "
 "or amounts in excess of which this Contract attaches, only loss or losses in respect of that portion of any "
 "Original Policy which the Reinsured retains net for its own account shall be included.",
 "12.2 The reinsurances listed in Schedule C as inuring shall inure to the benefit of the Reinsurers, and "
 "recoveries thereunder shall be deducted in arriving at the Ultimate Net Loss whether such recoveries are "
 "actually collected or not. The amount of the Reinsurers' liability hereunder shall not be increased by "
 "reason of the inability of the Reinsured to collect from any other reinsurers, whether specific or general, "
 "any amounts which may have become due from them, whether such inability arises from the insolvency of such "
 "other reinsurers or otherwise.",
 "12.3 Any reinsurance listed in Schedule C as disregarded shall be for the sole benefit of the Reinsured and "
 "shall be entirely disregarded for all purposes of this Contract.",
 "12.4 The Reinsured shall advise the Reinsurers' slip leader of any material change to the inuring "
 "reinsurances listed in Schedule C during the period of this Contract.",
]),
("ORIGINAL CONDITIONS", [
 "13.1 All reinsurances falling under this Contract shall be subject to the same terms, conditions, "
 "waivers, modifications and alterations as the respective Original Policies, and the Reinsurers shall be "
 "bound by all settlements made by the Reinsured, provided such settlements are within the terms and "
 "conditions of the Original Policies and within the terms and conditions of this Contract.",
 "13.2 Ex gratia settlements made by the Reinsured shall be included in the Ultimate Net Loss only with the "
 "prior written agreement of the Reinsurers' slip leader.",
]),
("PREMIUM", [
 "14.1 The Reinsured shall pay to the Reinsurers a premium for each Layer calculated by applying the "
 "Adjustable Rate stated in the Risk Details to the Reinsured's Gross Net Premium Income for the period of "
 "this Contract, subject to the Minimum Premium for that Layer.",
 "14.2 \"Gross Net Premium Income\" shall mean the gross premium written by the Reinsured on business covered "
 "hereunder, less cancellations, return premiums and premiums paid for reinsurances which inure to the benefit "
 "of this Contract, but before deduction of brokerage and commissions.",
 "14.3 The Reinsured shall pay a Deposit Premium for each Layer as stated in the Risk Details, payable in "
 "accordance with the Premium Payment Article. Within 90 days after expiry of this Contract the Reinsured shall "
 "render a statement of Gross Net Premium Income and the premium shall be adjusted accordingly, subject to the "
 "Minimum Premium.",
]),
("PREMIUM PAYMENT", [
 "15.1 The Deposit Premium shall be paid in four equal quarterly instalments in advance on 1 January, "
 "1 April, 1 July and 1 October 2026. Each instalment shall be paid to the Reinsurers within 60 days of its "
 "instalment date (the \"Settlement Due Date\").",
 "15.2 If any instalment is not paid by its Settlement Due Date, the Reinsurers (or the slip leader on behalf "
 "of all Reinsurers) shall have the right to give the Reinsured not less than 30 days' prior written notice of "
 "cancellation. If the premium due is paid in full within the notice period, the notice shall be automatically "
 "revoked. Cancellation shall be without prejudice to premium due for the period up to the date of "
 "cancellation.",
]),
("CURRENCY AND RATE OF EXCHANGE", [
 "16.1 The currency of this Contract is United States Dollars (USD), and all Retentions, Limits, Annual "
 "Aggregate Deductibles and Agreement Limits are expressed in USD.",
 "16.2 Where the Reinsured receives premiums or pays losses in currencies other than USD, such premiums and "
 "losses shall be converted into USD at the rates of exchange used by the Reinsured in its books of account "
 "on the date the premium is booked or the loss is paid by the Reinsured, as the case may be.",
 "16.3 Loss Adjustment Expenses incurred in a currency other than USD shall be converted at the rate of "
 "exchange used by the Reinsured on the date of payment of such expenses.",
 "16.4 For the purposes of determining whether the Retention has been exceeded, all amounts shall be converted "
 "into USD in accordance with 16.2 and 16.3 above, notwithstanding that the Original Policy may be expressed "
 "in another currency.",
]),
("NOTICE OF LOSS AND LOSS SETTLEMENTS", [
 "17.1 The Reinsured shall advise the Reinsurers, through the Intermediary, with reasonable promptness and in "
 "any event within 30 days, of any Loss Occurrence in which the Ultimate Net Loss has resulted in or is "
 "estimated to result in a claim hereunder, or which reaches 50% of the Retention of Layer 1, and shall "
 "notify any Loss Occurrence involving a Gulf of Mexico Named Windstorm, a fatality, a total or constructive "
 "total loss of any vessel or unit with an insured value (100%) exceeding USD 25,000,000, or a blowout, "
 "irrespective of the estimated amount.",
 "17.2 Inadvertent delay in notification shall not prejudice the Reinsured's right of recovery hereunder "
 "unless the Reinsurers have been materially prejudiced by such delay.",
 "17.3 Loss settlements shall be payable by the Reinsurers within 30 days of receipt of proof of loss "
 "acceptable to the Claims Agreement Parties.",
]),
("CLAIMS CONTROL AND CO-OPERATION", [
 "18.1 The Reinsured shall co-operate with the Reinsurers and shall, upon request, furnish all relevant "
 "information in respect of any loss or potential loss notified hereunder.",
 "18.2 In respect of any Loss Occurrence where the Ultimate Net Loss is estimated to exceed USD 10,000,000, "
 "the Reinsured shall consult with the Claims Agreement Parties (as stated in the Subscription Agreement) "
 "before agreeing to any settlement, and the Claims Agreement Parties shall have the right to appoint adjusters "
 "and to participate jointly with the Reinsured in the negotiation and settlement of such loss. Failure to "
 "comply with this provision shall not relieve the Reinsurers of liability save to the extent of any prejudice.",
]),
("CASH LOSS", [
 "19.1 In the event of the Reinsured paying a loss or series of losses which give rise to a claim hereunder "
 "in excess of USD 2,500,000 (100%), the Reinsurers shall pay their proportion of such loss in cash within "
 "14 days of receipt of the Reinsured's request together with supporting documentation, irrespective of the "
 "regular account settlement schedule.",
]),
("SALVAGE AND SUBROGATION", [
 "20.1 The Reinsurers shall be credited with their proportion of salvage, subrogation recoveries and general "
 "average and particular average recoveries, less the expenses of making such recoveries, in the inverse order "
 "of liability. The Reinsured shall enforce its rights to salvage and subrogation and shall not waive such "
 "rights without the consent of the Claims Agreement Parties.",
]),
("EXTENDED EXPIRATION", [
 "21.1 If this Contract expires while a Loss Occurrence subject to a period of consecutive hours under the "
 "Loss Occurrence Article is in progress, the Reinsurers shall be liable as if the entire Loss Occurrence had "
 "occurred during the period of this Contract, provided that no part of such Loss Occurrence is claimed against "
 "any renewal or replacement of this Contract.",
]),
("SPECIAL TERMINATION", [
 "22.1 The Reinsured shall have the right to terminate the participation of any Reinsurer hereunder by giving "
 "not less than 7 days' written notice, if at any time during the period of this Contract: (a) the Reinsurer's "
 "financial strength rating is downgraded below A- by Standard &amp; Poor's or A- by A.M. Best, or is withdrawn; "
 "(b) the Reinsurer's policyholders' surplus or shareholders' funds is reduced by more than 25% from the amount "
 "stated in its latest published accounts; (c) the Reinsurer has become insolvent, has been placed in "
 "liquidation, administration or receivership, or has had a scheme of arrangement proposed; (d) the Reinsurer "
 "has ceased underwriting new business or has merged with or been acquired by another entity; or (e) the "
 "Reinsurer's country of domicile becomes engaged in war (whether declared or not) with the country of domicile "
 "of the Reinsured.",
 "22.2 Termination under this Article shall be on a run-off basis, the terminated Reinsurer remaining liable "
 "for its share of losses occurring prior to the effective date of termination, and the terminated Reinsurer "
 "shall be entitled to premium pro rata temporis to that date. Alternatively, and at the Reinsured's sole "
 "option, termination may be on a cut-off basis with return of unearned premium and the terminated Reinsurer "
 "being released from liability for losses outstanding at the date of termination.",
]),
("COMMUTATION", [
 "23.1 At any time after 60 months from the expiry of this Contract, either the Reinsured or the Reinsurers "
 "(acting through the slip leader) may request that the outstanding liabilities of the Reinsurers in respect "
 "of losses hereunder be commuted. Commutation shall be by mutual agreement and, failing agreement as to the "
 "amount, by reference to an independent actuary appointed jointly by the parties, whose determination shall "
 "be final and binding.",
]),
("OFFSET", [
 "24.1 The Reinsured and the Reinsurers shall have the right to offset any balance or amounts due from one "
 "party to the other under the terms of this Contract. In the event of the insolvency of either party, offset "
 "shall only be allowed in accordance with the law of the jurisdiction of the insolvency proceedings.",
]),
("ACCESS TO RECORDS", [
 "25.1 The Reinsurers or their duly appointed representatives shall have the right at all reasonable times "
 "during and after the period of this Contract to inspect the books, records and documents of the Reinsured "
 "relating to business ceded hereunder. This right shall survive termination of this Contract for so long as "
 "either party has any claim against the other.",
]),
("ERRORS AND OMISSIONS", [
 "26.1 Inadvertent delays, errors or omissions made in connection with this Contract or any transaction "
 "hereunder shall not relieve either party from any liability which would have attached had such delay, error "
 "or omission not occurred, provided that such delay, error or omission is rectified as soon as possible after "
 "discovery.",
]),
("INSOLVENCY", [
 "27.1 In the event of the insolvency of the Reinsured, this reinsurance shall be payable directly to the "
 "Reinsured or to its liquidator, receiver, conservator or statutory successor on the basis of the liability of "
 "the Reinsured without diminution because of the insolvency of the Reinsured or because the liquidator, "
 "receiver, conservator or statutory successor has failed to pay all or a portion of any claim. This Article "
 "shall apply to Meridian Marine &amp; Energy Insurance Company in accordance with the Texas Insurance Code.",
]),
("INTERMEDIARY", [
 "28.1 Halyard Re Brokers Limited is hereby recognised as the Intermediary negotiating this Contract. All "
 "communications (including notices, statements, premiums, return premiums, commissions, taxes, losses, loss "
 "adjustment expenses, salvages and loss settlements) relating thereto shall be transmitted to the Reinsured or "
 "the Reinsurers through the Intermediary. Payments by the Reinsured to the Intermediary shall be deemed to "
 "constitute payment to the Reinsurers. Payments by the Reinsurers to the Intermediary shall be deemed to "
 "constitute payment to the Reinsured only to the extent that such payments are actually received by the "
 "Reinsured.",
]),
("TAXES", [
 "29.1 In consideration of the terms under which this Contract is issued, the Reinsured undertakes not to "
 "claim any deduction of the premium hereon when making tax returns, other than income or profits tax returns, "
 "to any state or territory of the United States of America or to the District of Columbia.",
 "29.2 Federal Excise Tax: Reinsurers who are domiciled outside the United States of America and who are not "
 "exempt from Federal Excise Tax by virtue of an applicable double taxation treaty shall allow for the purpose "
 "of paying the Federal Excise Tax the applicable percentage (currently 1%) of the premium payable hereon to "
 "the extent such premium is subject to such tax. In the event of any return of premium becoming due hereunder, "
 "the Reinsurers shall deduct the applicable percentage from the return premium payable.",
]),
("SANCTIONS", [
 "30.1 No Reinsurer shall be deemed to provide cover and no Reinsurer shall be liable to pay any claim or "
 "provide any benefit hereunder to the extent that the provision of such cover, payment of such claim or "
 "provision of such benefit would expose that Reinsurer to any sanction, prohibition or restriction under "
 "United Nations resolutions or the trade or economic sanctions, laws or regulations of the European Union, "
 "United Kingdom or United States of America. This Article shall be construed in accordance with the Sanction "
 "Limitation and Exclusion Clause (LMA3100), which is deemed incorporated herein.",
]),
("SEVERAL LIABILITY", [
 "31.1 The obligations of the Reinsurers under this Contract are several and not joint and are limited solely "
 "to the extent of their individual participations. The Reinsurers are not responsible for the participation "
 "of any co-reinsurer who for any reason does not satisfy all or part of its obligations.",
]),
("ARBITRATION", [
 "32.1 All matters in difference between the Reinsured and the Reinsurers in relation to this Contract, "
 "including its formation and validity, and whether arising during or after the period of this Contract, "
 "shall be referred to an arbitration tribunal in the manner hereinafter set out.",
 "32.2 Unless the parties agree upon a single arbitrator within 30 days of one receiving a written request from "
 "the other for arbitration, the claimant shall appoint its arbitrator and give written notice thereof to the "
 "respondent. Within 30 days of receiving such notice the respondent shall appoint its arbitrator, failing "
 "which the claimant may request the President of ARIAS (UK) to make the appointment. The two arbitrators shall "
 "appoint a third arbitrator before entering upon the reference. Arbitrators shall be persons with not less "
 "than ten years' experience of insurance or reinsurance.",
 "32.3 The seat of arbitration shall be London, England, and the arbitration shall be conducted in accordance "
 "with the ARIAS (UK) Arbitration Rules. The tribunal shall not be bound by the strict rules of evidence and "
 "shall make its award with a view to effecting the general purpose of this Contract in a reasonable manner "
 "rather than in accordance with a literal interpretation of the language.",
]),
("SERVICE OF SUIT", [
 "33.1 This Article applies only to Meridian Marine &amp; Energy Insurance Company and shall not be construed to "
 "conflict with or override the Arbitration Article. In the event of the failure of the Reinsurers to pay any "
 "amount claimed to be due hereunder, the Reinsurers, at the request of the Reinsured, will submit to the "
 "jurisdiction of a court of competent jurisdiction within the United States solely for the purpose of "
 "enforcing an arbitration award. Service of process may be made upon Calloway Pryce LLP, 1180 Avenue of the "
 "Americas, New York, NY 10036, who are authorised and directed to accept service on behalf of the Reinsurers.",
]),
("GOVERNING LAW AND JURISDICTION", [
 "34.1 This Contract shall be governed by and construed in accordance with the laws of England and Wales. "
 "Subject to the Arbitration Article, the courts of England and Wales shall have exclusive jurisdiction.",
]),
("CONFIDENTIALITY", [
 "35.1 The terms of this Contract and all information exchanged between the parties hereunder shall be "
 "treated as confidential and shall not be disclosed to any third party without the prior written consent of "
 "the other party, save to auditors, regulators, retrocessionaires, legal advisers and as required by law.",
]),
("DATA PROTECTION", [
 "36.1 Each party shall comply with applicable data protection legislation, including the UK General Data "
 "Protection Regulation and the Data Protection Act 2018, in respect of personal data processed in connection "
 "with this Contract.",
]),
("CONTRACTS (RIGHTS OF THIRD PARTIES) ACT 1999", [
 "37.1 A person who is not a party to this Contract shall have no right under the Contracts (Rights of Third "
 "Parties) Act 1999 to enforce any term of this Contract, but this does not affect any right or remedy of a "
 "third party which exists or is available apart from that Act.",
]),
("PRECEDENCE AND ENTIRE AGREEMENT", [
 "38.1 This Contract comprises the Risk Details, Information, Security Details, Subscription Agreement, Fiscal "
 "and Regulatory section, Broker Remuneration and Deductions section, this Wording, the Schedules and any "
 "Endorsements, which together constitute the entire agreement between the parties.",
 "38.2 In the event of any inconsistency or conflict between the Risk Details and this Wording, the Risk "
 "Details shall prevail. Endorsements agreed after inception shall prevail over both the Risk Details and this "
 "Wording to the extent expressly stated therein.",
]),
("NOTICES", [
 "39.1 All notices under this Contract shall be in writing and shall be delivered through the Intermediary by "
 "electronic mail or by means of the London market electronic placing platform, and shall be deemed received "
 "on the business day following transmission.",
]),
("REPORTS AND REMITTANCES", [
 "40.1 Within 45 days after the end of each calendar quarter the Reinsured shall furnish the Reinsurers, through the "
 "Intermediary, with a bordereau of all Loss Occurrences in which the Ultimate Net Loss (100%) is estimated to exceed "
 "USD 2,500,000, showing for each Loss Occurrence the date and description, the classes and Original Policies "
 "involved, losses paid to date, outstanding loss reserves and recoveries under inuring reinsurances.",
 "40.2 Within 90 days after expiry of this Contract the Reinsured shall furnish a statement of Gross Net Premium "
 "Income by class and by reinsured entity, certified by an officer of the Reinsured.",
]),
("LATE PAYMENTS", [
 "41.1 Any amount due from one party to the other which remains unpaid 30 days after its due date shall bear "
 "interest at the rate of the 3-month USD Secured Overnight Financing Rate (SOFR) plus 2% per annum, calculated from "
 "the due date until the date of payment, provided that interest shall not be payable on amounts which are the "
 "subject of a bona fide dispute until such dispute has been resolved.",
]),
("FUNDING OF RESERVES", [
 "42.1 This Article applies to any Reinsurer which is not authorised, accredited or certified as a reinsurer in the "
 "State of Texas (an \"Unauthorised Reinsurer\"), in respect of business ceded by Meridian Marine &amp; Energy "
 "Insurance Company only.",
 "42.2 Each Unauthorised Reinsurer shall, within 30 days of the Reinsured's request following each calendar "
 "quarter end, provide a clean, irrevocable and unconditional letter of credit issued by a qualified United States "
 "financial institution, or such other security as is acceptable to the Texas Department of Insurance, in an amount "
 "equal to its share of the Reinsured's outstanding loss reserves (including incurred but not reported reserves and "
 "Loss Adjustment Expense reserves) and unearned premium hereunder.",
 "42.3 The Reinsured may draw upon such security at any time, without diminution because of the insolvency of the "
 "Reinsured or of the Unauthorised Reinsurer, for the purposes of reimbursing itself for the Unauthorised Reinsurer's "
 "share of losses paid and unpaid, unearned premium returnable, and any other amounts due and unpaid hereunder.",
]),
("CHANGE OF CONTROL OF THE REINSURED", [
 "43.1 Should the Reinsured be acquired by or merged with another entity, or should more than 50% of the voting "
 "share capital of the Reinsured pass into the control of any entity not controlling it at inception, the Reinsured "
 "shall notify the Reinsurers within 30 days, and the Reinsurers (acting by the slip leader for each Layer) may "
 "within 30 days of such notice elect to terminate their participation on a run-off basis on 30 days' written notice.",
]),
("UTMOST GOOD FAITH AND REPRESENTATIONS", [
 "44.1 This Contract is a contract of utmost good faith. The information set out in the Information section was "
 "provided by the Reinsured to the best of its knowledge and belief and was relied upon by the Reinsurers in "
 "accepting this Contract, but shall not constitute a warranty. The duty of fair presentation under the Insurance "
 "Act 2015 shall apply.",
]),
]
