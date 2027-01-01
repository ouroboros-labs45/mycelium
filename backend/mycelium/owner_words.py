"""How owners say things. "The cafes pay me late" means the same as "overdue receivables".

Each rule joins who or what (a supplier, a parcel, a worker) to what goes wrong. A negation between the two
parts ends the match, because "suppliers are never late" is good news. Rules run in order and a later rule
cannot reuse words an earlier one already explained.
"""
from __future__ import annotations

import re

NOT = r"(?:no|not|never|nobody|nothing|none|without|rarely|seldom|hardly|cannot|\w+n['’]t)"
FAIL = r"(?:never|rarely|hardly ever|seldom|cannot|can not|do not|does not|did not|will not|not|\w+n['’]t|fail(?:s|ed)? to|forget(?:s|ting)? to|forgot to)"


def gap(n: int) -> str:
    """Up to n ordinary words. Never crosses a negation or a comma."""
    return rf"(?:(?!{NOT}\b)[\w'’%&-]+\s+){{0,{n}}}?"


def run(n: int) -> str:
    """Like gap, but may cross commas, for lists such as "fuel, rent and parts"."""
    return rf"(?:(?!{NOT}\b)[\w'’%&/().-]+,?\s+){{0,{n}}}?"


LATE = (r"(?:late|delayed|behind schedule|behind time|slowly|(?:hours|days|weeks|months) (?:behind|after|past))"
        r"(?!\s+(?:night|nights|shift|shifts|evening|evenings|bookings?|slots?|hours|lunch|dinner|opening|at night|in the evening|on (?:mon|tues|wednes|thurs|fri|satur|sun)days?))")
SUPPLIER = r"(?:suppliers?|vendors?|wholesalers?|distributors?|merchants?|manufacturers?|importers?|mills?|farmers?|subcontractors?|contractors?)"
CUSTOMER = r"(?:customers?|clients?|buyers?|patients?|guests?|students?|members?|subscribers?|tenants?|shoppers?|diners?|regulars?|learners?)"
BOOKER = r"(?:people|they|parents?|visitors?|attendees?|" + CUSTOMER[3:]
WORKER = (r"(?:staff|workers?|employees?|helpers?|hands|cooks?|chefs?|drivers?|packers?|nurses?|waiters?|cleaners?|technicians?|"
          r"mechanics?|tailors?|teachers?|trainers?|stylists?|carpenters?|electricians?|plumbers?|labou?rers?|labou?r|manpower|crew)")
GOODS_OUT = r"(?:orders?|parcels?|packages?|shipments?|deliver(?:y|ies)|consignments?|couriers?|drivers?|trucks?|food|meals)"
LEAD = r"(?:leads?|enquir(?:y|ies)|inquir(?:y|ies)|prospects?|quotes?|quotations?|estimates?|proposals?)"
JOB = r"(?:jobs?|projects?|builds?|renovations?|installations?|works?|sites?|repairs)"
NOT_GOODS = (r"(?!(?:the|our|my|their|his|her|its|your|people|they|it|we|i|he|she|you|who|that|which|this|these|those|and|but|or|so|always|often|usually|never|is|are|"
             r"still|just|also|then|money|payments?|jobs?|projects?|bills?|invoices?|" + f"{CUSTOMER}|{WORKER}|{GOODS_OUT}|{LEAD}" + r")\b)")

COST = (r"(?:costs?|prices?|premiums?|insurance|fuel|diesel|rents?|wages?|utilit(?:y|ies)|tariffs?|expenses?|fees|electricity|heating|overheads?|inflation|"
        r"taxes|materials?|ingredients?|parts|supplies|everything|labou?r rates?|(?:interest|freight|shipping|labou?r) rates?)")
IS = r"(?:is|are|was|were|be|been|being|has|have|had|keeps?|remains?|gets?|getting|got|going|goes|gone|went|continues?|just|now)"
HELP = rf"(?:{WORKER}|people|help(?! (?:with|from|to)\b)|techs?|machinists|operators?|someone|anyone|personnel|applicants?|candidates?|engineers?|\w+smiths?|labou?r/\w+)"
TOUGH = r"(?:hard|harder|tough|tougher|difficult|difficulty|impossible|struggl\w+|challeng\w+|trouble|unable|problems?|issues?|obstacle|worst|nightmare|nonexistent)"
FEWER = r"(?:down|slow|slower|slowing|slowed|declin\w+|drop\w*|lower|off|dead|quiet|fall\w*|fell|decreas\w+|in decline|weak\w*|stagnant)"

RULES = (
    ("Follow-ups", (
        rf"{FAIL}\s+(?:\w+\s+)?follow(?:ing|ed)?[- ]?up", r"forget(?:s|ting)?\s+(?:to\s+)?(?:call|ring|phone|chase|contact|follow)\w*",
        rf"{LEAD}\s+{gap(6)}(?:go(?:es)? (?:nowhere|cold|quiet)|dry up|disappear\w*|(?:get|are|is) (?:lost|forgotten|missed)|slip\w*)",
        rf"{LEAD}\s+{gap(6)}{FAIL}\s+{gap(3)}(?:hear|call|repl|follow|answer|convert|contact|chase|come back|get back|get)\w*",
        rf"(?:{CUSTOMER}|{LEAD}|they)\s+{FAIL}\s+(?:reply|respond|get back|call back)\b", r"never hear(?:s|d)? back",
        rf"los(?:e|es|ing|t)\s+{gap(3)}(?:deals|leads|enquiries|jobs to)")),
    ("Getting paid", (
        rf"(?:pay|pays|paid|paying|settles?|settled)\s+{gap(4)}{LATE}",
        rf"tak(?:e|es|ing)\s+{gap(3)}(?:ages|forever|days|weeks|months|too long|so long|long|a long time)\s+(?:to|before they|and still)\s+(?:pay|settle|clear)",
        rf"(?:pay|pays|paid|settles?)\s+{gap(3)}(?:weeks|months|days) (?:later?|after|past)",
        rf"{FAIL}\s+(?:\w+\s+)?(?:pay|paid|settled?|clear(?:ed)? (?:their|the|his|her))\b(?!\s+(?:them|employees|staff|workers|people|rents?|wages|salaries|enough|our|ourselves|more|attention))",
        rf"(?:{CUSTOMER}|accounts)\s+{gap(3)}(?:struggl\w+|slow|slower|refus\w+)\s+(?:to\s+)?(?:pay|settle)\w*", r"\w+\s+(?:still\s+)?owes?\s+(?:me|us)",
        rf"(?:wait|waits|waiting)\s+{gap(2)}(?:for|on)\s+{gap(3)}(?:payments?|money)|waiting to (?:be|get) paid",
        rf"chas(?:e|es|ing)\s+{gap(3)}(?:payments?|money|invoices?|bills?|dues|cheques?|checks?)",
        rf"(?:money|payments?|invoices?|bills?|dues)\s+{gap(3)}(?:stuck|held up|{LATE}|unpaid|pending)", r"bad debts?",
        rf"{FAIL}\s+get(?:ting)?\s+paid")),
    ("Suppliers", (
        rf"supply[- ]chains?\s+{run(3)}(?:hurt\w*|challeng\w*|disrupt\w*|problems?|issues?|delays?)",
        r"(?:shipping|supply|delivery) disruptions?",
        rf"{SUPPLIER}\s+{gap(5)}(?:{LATE}|delays?|let(?:s|ting)? (?:us|me) down|unreliable|slow|forgets?|short[- ]?(?:ships?|deliver\w*)|mess\w* up)",
        rf"{SUPPLIER}\s+{gap(3)}{FAIL}\s+{gap(4)}(?:on time|in time|when|what|deliver\w*|show|turn|come|send|answer)",
        rf"{NOT_GOODS}[\w-]+\s+(?:(?:always|often|usually|sometimes|still|is|are|keeps?|from \w+)\s+){{0,2}}(?:comes?|came|coming|arrives?|arrived|arriving|turns? up|gets? here|reach(?:es)? us)\s+{gap(3)}{LATE}",
        rf"{NOT_GOODS}[\w-]+\s+{FAIL}\s+{gap(1)}(?:comes?|arrives?|turns? up|gets? here|reach(?:es)? us)\s+{gap(3)}(?:on time|in time|when|on the)",
        r"(?:extended|long|longer|growing)\s+(?:supplier\s+)?lead[- ]times?", rf"(?:difficulty|trouble|problems?|hard|struggl\w+)\s+{gap(3)}(?:get|getting)\s+{gap(2)}(?:supplies|materials?|parts|stock|ingredients)\b",
        rf"(?:materials?|parts|supplies|stock|ingredients?)\s+{gap(2)}(?:deliver(?:y|ies)|lead)\s+(?:times?\s+)?{gap(2)}(?:tak\w+|hurt\w*|slow\w*|long\w*|late)",
        rf"(?:wait|waits|waiting)\s+{gap(2)}(?:for|on)\s+{gap(4)}(?:{SUPPLIER}|parts|materials?|stock|ingredients|supplies)")),
    ("Stock", (
        rf"(?:run|runs|running|ran)\s+{gap(3)}(?:out|short|low)\s+(?:of|on)\s+(?!{gap(1)}(?:time|money|cash|patience|space|room|{WORKER}|people)\b)[\w-]+",
        rf"(?:run|runs|running|ran)\s+(?:out|short)$", rf"{FAIL}\s+(?:been\s+|get\s+)?(?:re)?-?(?:order|stock)(?:ed|ing)?\s+{gap(4)}(?:in time|on time|early|soon|enough|quickly)",
        rf"(?:always|often|keep|constantly|usually|forever|are|is|we're)\s+{gap(2)}(?:short of|low on|missing)\s+(?!{gap(1)}(?:{WORKER}|people|time|money|cash)\b)[\w-]+",
        rf"sells?\s+out\s+{gap(2)}(?:too|before|early|fast)", rf"{FAIL}\s+(?:\w+\s+)?(?:have|find|keep|get)\s+{gap(4)}in stock",
        rf"{FAIL}\s+(?:\w+\s+)?(?:have|find|get)\s+(?:the\s+|enough\s+)?(?:right\s+)?(?:stock|parts|spares|ingredients|materials)",
        r"(?:dead|old|unsold|too much) stock|overstock\w*")),
    ("Bookings", (
        rf"{BOOKER}\s+{gap(6)}(?:{FAIL})\s+(?:\w+\s+)?(?:show(?:ing)?(?:\s+up)?|turn(?:ing)?\s+up|attend|come|arrive)\b(?!\s+back)",
        rf"(?:book|books|booked|reserve\w*)\s+{gap(4)}{FAIL}\s+(?:\w+\s+)?(?:show|turn up|come|attend)",
        rf"(?:forget|forgets|forgot|miss|misses)\s+{gap(2)}(?:appointments?|bookings?|sessions?|class|classes|lessons?|slots?)",
        rf"cancel\w*\s+{gap(3)}(?:last[- ]minute|short notice|same day|on the day)|last[- ]minute cancel\w*",
        rf"book(?:ed|s|ing|ings)?\s+{gap(4)}(?:same|twice|overlap\w*|at once|clash\w*)", r"(?:bookings?|appointments?|schedules?|calendars?)\s+(?:\w+\s+)?(?:clash|overlap|mixed up)\w*")),
    ("Staffing", (
        rf"(?:nobody|no one|few people|people (?:do not|don['’]t))\s+{gap(1)}wants? to work",
        rf"\b(?:no|not enough|few|zero)\s+(?:qualified|skilled|good|trained|reliable)\s+(?:{HELP}|applications?)",
        rf"{FAIL}\s+(?:\w+\s+)?(?:find|get|hire)\s+(?:anyone|someone|people|staff|help)\b",
        rf"(?:find|finding|hire|hiring)\s+(?:people|someone|anyone)\s+who\s+(?:wants?|can|will)",
        rf"we need\s+{gap(2)}(?:employees|staff|workers|helpers)|labou?r struggle",
        rf"{TOUGH}\s+to\s+(?:find|hire|get|keep)\s+{gap(2)}(?:assistants?|hygienists?|programmers?|managers?|bakers?|barbers?|cashiers?|tutors?)",
        rf"{HELP}\s+{gap(2)}in short supply",
        rf"{FAIL}\s+(?:\w+\s+)?(?:have|having|get|find|got|hire|keep|recruit|be)?\s*{gap(1)}(?:enough|good|any|reliable|skilled|qualified|trained),?\s+{run(2)}(?:{WORKER}|people)\b",
        rf"(?:{FAIL}|hard to|struggl\w+ to|difficult to|unable to|trying to)\s+(?:\w+\s+)?(?:find|get|hire|keep|retain|recruit|replace)\s+{gap(3)}(?:{WORKER}|people)\b",
        rf"(?:{WORKER}|people)\s+(?:who work here\s+)?{gap(3)}(?:quit\w*|resign\w*|walk(?:ing)? out|call(?:s|ing)? in sick|absent)",
        rf"{WORKER}\s+{gap(2)}(?:leave|leaves|leaving|left)(?!\s+(?:at|by|with|for|work|home|on|the|their|early|a)\b)",
        rf"{WORKER}\s+{gap(2)}(?:{FAIL}\s+(?:\w+\s+)?(?:show|turn up|come)|{LATE})",
        rf"(?:short of|short on|too few|lack of|shortage of)\s+{gap(2)}(?:{WORKER}|people|hands)", r"(?:staff|high|employee) turnover",
        rf"{TOUGH}\s+{run(8)}(?:find|finding|fill|filling|hire|hiring|recruit\w*|retain\w*|attract\w*|get|getting|keep|keeping)\b(?:/\w+)?\s+{run(6)}{HELP}",
        rf"(?:find|finding|hiring|recruiting|getting|keeping)\b\s+{run(7)}{HELP}\s+{run(7)}(?:{TOUGH}|slowing)", rf"{TOUGH}\s+{gap(4)}hiring",
        rf"{HELP}\s+(?:is|are|gets?|getting)\s+{gap(3)}(?:{TOUGH}|slim)(?:\s+to\s+(?:find|get|hire|keep|come by))?",
        rf"(?:labou?r|staff|skills?|driver)\s+{gap(1)}shortages?", rf"(?:lack of|need for|need|needs)\s+{run(2)}(?:skilled|qualified|experienced|higher-skilled|labou?r|good (?:people|workers|help))",
        r"positions? (?:open|unfilled)|unfilled (?:positions?|jobs|roles)")),
    ("Keeping customers", (
        rf"(?:{CUSTOMER}|people who (?:join|buy|sign up))\s+{gap(6)}(?:leave|leaves|leaving|left|quit\w*)(?!\s+(?:with|without|at|a|us|me|happy|good|bad|great|feedback|messages?|deposits?|reviews?|their)\b)",
        rf"{CUSTOMER}\s+{gap(4)}(?:(?<!can )cancel\w*|drop(?:s|ping|ped)?\s+(?:out|off)|stop(?:s|ped|ping)?\s+(?:coming|buying|ordering|visiting)|switch\w*|disappear\w*)",
        rf"{CUSTOMER}\s+{gap(3)}{FAIL}\s+(?:\w+\s+)?(?:come back|return|renew|buy again|order again)", rf"(?:buy|come|order)s?\s+(?:only\s+)?once\s+and\s+{FAIL}",
        rf"los(?:e|es|ing|t)\s+{gap(3)}{CUSTOMER}")),
    ("Delivery", (
        rf"{GOODS_OUT}\s+{gap(6)}{LATE}", rf"(?:jobs?|goods|products|things)\s+{gap(1)}(?:go|goes|going|went|leave|ship|reach)\s+{gap(4)}{LATE}",
        rf"(?:we|i|{GOODS_OUT})\s+{gap(2)}(?:deliver|ship|dispatch)\s+{gap(3)}{LATE}",
        rf"(?:we|i|{GOODS_OUT})\s+{gap(3)}{FAIL}\s+(?:\w+\s+)?(?:deliver|ship|dispatch|reach|arrive|go out|leave|get there)\w*\s+{gap(4)}(?:on time|in time|when)",
        rf"(?:los(?:e|es|ing|t)|damag(?:e|es|ing|ed))\s+{gap(3)}(?:parcels?|packages?|shipments?|deliver(?:y|ies))",
        rf"{CUSTOMER}\s+{gap(3)}wait\w*\s+{gap(5)}(?:orders?|deliver(?:y|ies)|food|parcels?)")),
    ("Customer replies", (
        rf"(?:no one|nobody|no-one)\s+(?:\w+\s+)?(?:repl(?:y|ies)|answers?|responds?|picks? up|calls? back)",
        rf"(?:we|i|staff|team)\s+(?:\w+\s+)?{FAIL}\s+(?:\w+\s+)?(?:reply|answer|respond|get back|keep up with (?:messages|calls|emails))",
        rf"wait\w*\s+{gap(5)}(?:for|to)\s+{gap(3)}(?:answers?|repl(?:y|ies)|responses?|call back|callback|hear from us)",
        rf"tak(?:e|es|ing)\s+{gap(6)}to\s+(?:reply|answer|respond|get back)", rf"{CUSTOMER}\s+{gap(3)}complain\w*", r"(?:lots of|many|more|constant|too many)\s+complaints?",
        rf"(?:messages?|emails?|calls?|tickets?|dms)\s+{gap(4)}(?:pile\w* up|piling up|unanswered|unread|(?:get|are|go) (?:missed|lost|ignored))",
        r"missed calls|too many (?:messages|emails|calls)")),
    ("Quality", (
        rf"(?:send|sends|sending|sent)\s+{gap(3)}back\b", r"(?:comes?|came|coming)\s+back\s+(?:with|broken|damaged|faulty|because|for repair)",
        rf"(?:redo|redoing|re-do|fix|fixing|correct|correcting)\s+{gap(3)}(?:work|jobs?|mistakes?|errors?|it)\b",
        rf"(?:same|jobs?|work|things?|everything|it)\s+{gap(2)}twice", rf"(?:make|makes|making|made|full of|too many|lots of)\s+{gap(2)}(?:mistakes|errors)",
        r"(?:wrong|incorrect)\s+(?:orders?|items?|sizes?|colou?rs?|parts?)", rf"(?:arrives?|items?|products?|goods|pieces)\s+{gap(2)}(?:broken|damaged|faulty|cracked)",
        rf"(?:finish|quality|workmanship)\s+{gap(3)}(?:bad|poor|uneven|inconsistent|patchy|drops?|varies|slipp\w+)", rf"(?:lots of|too many|so many)\s+returns")),
    ("Deadlines", (
        rf"{JOB}\s+{gap(4)}(?:longer|overruns?|overrunning|drags?|dragging|runs? over|running over|slip\w*|{LATE}|(?:hours|days|weeks|months) behind|behind)",
        r"(?:longer|more time)\s+than\s+(?:we\s+|i\s+)?(?:promised|planned|expected|quoted|agreed|said)", rf"{FAIL}\s+(?:\w+\s+)?finish\w*\s+{gap(4)}(?:on time|in time)")),
    ("Waste", (
        rf"(?:throw|throws|throwing|threw|chuck\w*|dump\w*)\s+{gap(7)}(?:away|out|in the bin)", rf"(?:bin|bins|binning|dump|scrap|discard)\s+{gap(1)}(?:loads|lots|tons|too much|so much|half|a lot|plenty|kilos|trays|leftover)",
        rf"(?:too much|so much|a lot of|lots of)\s+{gap(3)}(?:is\s+|gets\s+|goes to\s+)?(?:wasted?|scrap)\b", rf"wast(?:e|es|ed|ing)\s+(?!{gap(3)}(?:time|hours|days|money|evenings?)\b){gap(2)}(?:lot|much|many|half|kilos?|food|material|cloth|wood|stock|flour|meat|milk|paper|metal)",
        rf"(?:goes|go|going|ends? up|ending up)\s+{gap(2)}(?:to waste|off before|in the (?:bin|trash|garbage|skip)|(?:as|for) scrap|past its date)", r"(?:expires?|spoils?|goes off|rots?)\s+(?:before|on the shelf|in the)")),
    ("Costs", (
        rf"{COST}\s+{run(6)}(?:have|has|need|needs)\s+to\s+(?:drop|go down|stop)",
        rf"(?:biggest|largest|main|highest)\s+(?:costs?|expenses?)",
        rf"(?:supplies|materials|parts|ingredients)\s+cost\s+more|(?:less|fewer) profits?",
        rf"(?:wish|hope)\s+(?:i|we)\s+could\s+afford|do something about\s+{gap(3)}(?:costs?|prices?)",
        rf"(?:because of|due to)\s+{gap(2)}(?:fuel|material|shipping|freight|labou?r|insurance)\s+costs",
        rf"(?:keep|get)\s+{run(4)}(?:{COST})\s+(?:down|under control)",
        rf"{TOUGH}\s+{run(4)}(?:afford|provide|cover)\s+{run(5)}{COST}",
        rf"{COST}\s+{run(4)}(?:have to|need to|must) come down",
        rf"{COST}\s+{run(4)}(?:is|are)\s+{gap(4)}(?:threats?|expense|obstacle)\b",
        rf"(?:hideous|ridiculous|unsustainable|crushing|skyrocketing)\s+{gap(2)}(?:costs?|prices?|premiums?|inflation)",
        rf"(?:profit\w*|margins?|earnings|bottom line)\s+{IS}\s+(?:been\s+)?{gap(2)}(?:down|lower|fall\w*|dropp\w*|shrink\w*)",
        rf"(?:eat\w* up|limit\w*|decreas\w+)\s+{gap(3)}(?:margins?|profit\w*|bottom line)",
        rf"{COST},?\s+{run(9)}{IS}\s+{gap(5)}(?:up(?! to)|ris(?:e|en|ing)|increas\w+|high|higher|highest|doubled|tripled|twice|expensive|outrageous|unaffordable|unsustainable|ridiculous|unbearable|brutal|upward|climb\w+|grow\w+|out of control|too much|all-time high|a (?:major|big|huge|heavy) \w+)",
        rf"{COST},?\s+{run(9)}(?:through the roof|out of (?:control|this world)|(?:kill|crush|drown|hurt|squeez|eat|smother|threaten|impact|affect|hit|destroy)\w*|(?:severe|big|huge) impact|not sustainable|hard to survive|a (?:burden|disaster)|too expensive)",
        rf"(?:high|higher|rising|risen|increase[sd]?|increasing|soaring|expensive|added|extra)\s+(?:in\s+|the\s+)?{gap(3)}(?:costs?|prices?|premiums?|rents?|wages|fees|expenses?|taxes|bills|(?:interest|freight|labou?r) rates?)",
        rf"(?:costs?|prices?|premiums?|rents?|wages|fees|taxes)\s+(?:increases?|hikes?|rises?)", rf"(?:concerns?|challenges?|problems?|burdens?|obstacles?|issues?)\s+(?:is|are|:)\s+{run(5)}(?:{COST})",
        rf"{COST}\s+{run(5)}(?:is|are)\s+{gap(3)}(?:concerns?|challenges?|problems?|burdens?|obstacles?)", r"(?:zero|no|little|little to no|less)[- ]profits?", r"(?:at|with) a loss\b",
        rf"(?:costs?|prices?|rents?|wages|fees|bills|ingredients?|materials?|fuel|electricity|tariffs?)\s+(?:(?!and\b|{NOT}\b)[\w'’-]+\s+){{0,3}}?(?:going up|goes up|go up|gone up|went up|rise|rises|rising|risen|increas\w+|too high|killing|eating|climb\w*|doubled|expensive)",
        r"(?:rising|higher|increasing|soaring)\s+(?:\w+\s+)?(?:costs?|prices?|rents?|wages|bills)", rf"(?:margins?|profits?)\s+{gap(4)}(?:thin|tiny|shrink\w*|small|falling|low|squeezed|gone|down|disappear\w*)",
        rf"(?:busy|work|sell|working|selling)\s+{gap(5)}(?:but|yet)?\s*{gap(3)}{FAIL}\s+{gap(3)}(?:profit|make any money|make money)", rf"{FAIL}\s+(?:\w+\s+)?(?:make|making|made)\s+{gap(2)}(?:profit|money|any profit)", rf"(?:reduc\w+|hurt\w*|eat\w* into|impact\w*)\s+{gap(4)}(?:margins?|profit\w*)",
        rf"{FAIL}\s+know\s+{gap(5)}(?:cost|costs|profit|margin|price)\b")),
    ("Finding customers", (
        rf"(?:online|amazon|imports?|big[- ]box|chains?|corporations?|competitors?|supermarkets?)\s+{run(6)}(?:tak(?:e|en|ing)|kill\w*|hurt\w*|damag\w*|steal\w*)\s+{run(6)}(?:sales|customers|business)",
        rf"(?:business|sales)\s+(?:has been|have been|is|are)\s+(?:damaged|hurt|hit|killed)\s+by",
        rf"(?:{CUSTOMER}|people|consumers)\s+(?:are\s+)?{gap(6)}(?:cut(?:ting)?\s+back|nervous to spend|cash-poor|unwilling to|more careful with)",
        r"cuts? down on (?:our|my) sales|no longer (?:can )?compete",
        rf"(?:demand|sales|orders)\s+{gap(5)}(?:is|are|has been|have been)\s+{gap(2)}{FEWER}",
        r"(?:decreased|weak|poor|reduced|declining|falling) (?:sales|business|demand|revenues?)",
        rf"(?:experienc\w+|seeing|see|hit by)\s+{gap(2)}(?:slowdown|drop|decline)",
        r"(?:less|no|little)\s+(?:disposable income|money (?:left )?(?:to spend|for our))",
        rf"los(?:e|es|ing|t)\s+{gap(3)}(?:our|my|the)\s+market",
        rf"compet(?:e|ing|ition)\s+{run(6)}(?:{TOUGH}|fierce)|undercut\w*",
        rf"(?:sales|business|work|revenues?|customer (?:count|traffic)|foot traffic|traffic|demand|orders|bookings|numbers|things)\s+{gap(2)}(?:is|are|was|were|has|have|been|seem|continue(?:s|d)? to)\s+{gap(4)}{FEWER}\b(?! (?:to|payment))",
        rf"(?:decreas\w*|declin\w*|drop|downward trend|slowdown|reduction)\s+(?:in|of)\s+{gap(2)}(?:sales|revenues?|business|customers|orders|bookings|demand)", r"slow(?:s|ed|ing)? (?:my |our )?(?:business|sales)",
        rf"(?:{CUSTOMER}|people|consumers|companies)\s+{gap(3)}(?:spend\w*\s+(?:a lot\s+)?less|cut(?:ting)?\s+back|hold(?:ing)?\s+off|postpon\w+|squeamish|buy(?:ing)?\s+online|purchas\w+\s+online|shop(?:ping)?\s+online)",
        rf"(?:{CUSTOMER}|people|consumers)\s+{gap(3)}{FAIL}\s+(?:\w+\s+)?(?:spend\w*|buy\w*|have (?:the|any|much) (?:money|disposable))", rf"los(?:e|es|ing|t)\s+{gap(2)}(?:sales|business)",
        rf"(?:{FAIL}|{TOUGH})\s+{gap(4)}(?:to\s+)?compete", rf"(?:fewer|less)\s+(?:\w+\s+)?(?:customers|clients|sales|orders|business)\b",
        rf"{FAIL}\s+(?:\w+\s+)?(?:have|get|getting|find|finding|attract|reach|bring in|be)?\s*{gap(1)}(?:enough|new|more|any)\s+{gap(2)}(?:{CUSTOMER}|orders|sales|bookings|business|footfall|visitors)\b",
        rf"(?:hard to|struggl\w+ to|difficult to|unable to|trying to|need to)\s+(?:find|get|attract|reach|win|bring in)\s+{gap(3)}(?:{CUSTOMER}|orders|sales|business)",
        rf"(?:sales|footfall|orders|bookings|business|walk-ins)\s+(?:is|are|have|has|keep|keeps)\s+{gap(2)}(?:slow|down|dropped|dropping|falling|fallen|dead|quiet|low|slowed)",
        r"(?:too few|more|need new)\s+(?:customers|clients|buyers|patients|students)(?=\s*$)|(?:empty|quiet)\s+(?:tables|shop|restaurant|weekdays|afternoons|rooms|seats|chairs)", rf"(?:nobody|no one|few people)\s+(?:knows?|has heard|have heard|finds?)\s+{gap(2)}(?:us|me|our|about|we)")),
    ("Cash", (
        rf"(?:affect\w*|hurt\w*|squeez\w*|kill\w*)\s+{gap(3)}cash[- ]?flow",
        rf"(?:challenges?|problems?|issues?|worr(?:y|ies)|struggles?)\s+{run(6)}(?:is|are)\s+{gap(2)}cash[- ]?flow",
        rf"(?:uneven|poor|bad|tight|negative|irregular|unpredictable|manag\w+|struggl\w+ with|problems? with|trouble with|worr\w+ about)\s+{gap(3)}cash[- ]?flow",
        rf"cash[- ]?flow\s+{gap(4)}(?:problems?|issues?|tight|uneven|hurt\w*|gaps?|trouble|hard|nightmare|suffer\w*|killing|squeez\w*)", rf"(?:money|cash|capital)\s+(?:is|are|gets)\s+{gap(2)}tight",
        r"barely (?:have )?enough to (?:cover|pay)", rf"{FAIL}\s+have\s+{gap(1)}(?:steady|regular) income", r"(?:run(?:s|ning)?|ran)\s+(?:out of|short of|low on)\s+(?:money|cash)", rf"(?:{FAIL}|struggl\w+ to|hard to|barely)\s+(?:\w+\s+)?(?:pay|cover|afford|make)\s+{gap(2)}(?:rent|salaries|wages|payroll|bills|staff)",
        r"(?:short of|low on)\s+(?:money|cash)")),
    ("Paperwork", (
        r"too many (?:regulations|forms|rules|reports|permits)",
        rf"(?:red tape|regulations?|permitting)\s+{run(9)}(?:hindrance|grow(?:s|ing)?|confusing|restrictive|more)",
        r"(?:red tape|paperwork|regulations?|compliance)\s+(?:is|are)\s+(?:also\s+)?(?:a\s+)?(?:\w+\s+)?(?:problem|burden|headache|drag)",
        rf"(?:drag|problem|burden|challenge|headache|obstacle)s?\s+{run(7)}(?:is|are)\s+{run(3)}(?:regulations?|red tape|paperwork|compliance|permits?)",
        rf"(?:permits?|regulations?)\s+{run(4)}(?:nightmare|months|weeks|forever|delay\w*|smother\w*|stifl\w*)",
        rf"(?:spend|spends|spending|waste|wastes|wasting|lose|losing)\s+{gap(6)}(?:hours?|days?|evenings?|nights?|weekends?|time|sundays?)\s+{gap(3)}(?:paperwork|admin|invoic\w+|data entry|typing|spreadsheets?|excel|accounts|books|bookkeeping|gst|tax(?:es)?|forms|reports|copying)",
        r"(?:too much|drowning in|buried in|behind on|hate(?: doing)?)\s+(?:the\s+|my\s+)?(?:red tape|paperwork|admin|data entry|spreadsheets?|bookkeeping|accounts|forms|taxes)", rf"(?:paperwork|admin|bookkeeping|data entry|gst|compliance|regulations?|red tape)\s+{run(4)}(?:takes?|eats?|kill\w*|piles?|piling|nightmare|behind|too much|crush\w*)",
        r"(?:everything|records?|orders?|it all|bookings?|stock)\s+(?:is|are|lives?)\s+(?:kept\s+|still\s+)?(?:on|in)\s+(?:paper|notebooks?|a notebook|whatsapp|my head|registers?)")),
)
RULES = tuple((team, tuple(re.compile(r"\b(?:" + p + ")" + ("" if p.endswith(("$", ")(?=\\s*$)")) else r"(?!\w)"), re.I) for p in patterns))
              for team, patterns in RULES)

# "We sell scrap metal", "we help firms collect overdue invoices": what they do, not what goes wrong.
OFFER = re.compile(r"(?:^|(?<=, )|(?<=\band ))(?:we|i)\s+(?:also\s+)?help\b(?:(?!\s+(?:but|so|because)\b)[^,;:])*|(?:^|(?<=, )|(?<=\band ))(?:we|i|our (?:company|firm|agency|team|shop|studio))\s+(?:also\s+)?(?:sell|help|offer|collect|recycle|repair|buy|provide|teach|rent|hire out|consult|advise|insure)\b"
                   r"(?:(?!\s+(?:and|but|so|because|yet|however|which|who|while)\b)[^,;:])*", re.I)
# Reads like a complaint. Used only to admit we did not understand it.
COMPLAINT = re.compile(r"\b(?:struggl\w+|problems?|issues?|difficult to|hard to|nightmare|mess|messy|chaos|confus\w+|can['’]?t|cannot|too (?:slow|many|much|long|few|often)"
                       r"|keeps? \w+ing|nobody|no one|wrong|stuck|fail\w*|behind|forget\w*|hate|stress\w*|worst|losing|lose|slow|" + LATE + r"|breaks? down|broken)\b", re.I)
# Said to be over, imagined, or quoted. Nothing in the clause counts.
SETTLED = re.compile(r"\b(?:resolved|fixed (?:it|this|that|our|the)|solved|used to|no longer(?! (?:can|able|compete))|any ?more|hypothetical|if|might|avoid|prevent|example|ignore"
                     r"|stopped (?:running|losing|having|wasting|missing|being|getting))\b", re.I)
NEGATED = re.compile(rf"\b{NOT}\b(?![- ]shows?)", re.I)
# A new subject starts a new thought, so an earlier "not" stops applying. "no delays or defects" stays one thought.
NEW_THOUGHT = re.compile(r"(?:,\s*)?\b(?:so|because|since|while|when(?! (?:they|we|he|she|it)\b)|but|however|yet)\s+|(?:,\s*|\band\s+)(?=(?:we|our|my|i|the|they|it|half|some|most|nobody|no one|"
                         rf"(?!labou?r\b){WORKER}|{CUSTOMER}|{SUPPLIER}|{GOODS_OUT}|{LEAD}|{JOB}|people|sometimes|then)\b)", re.I)
OWED = re.compile(r"\b(?:we|i)\s+(?:still\s+|also\s+|often\s+|always\s+|sometimes\s+)*(?:owe|pay|have to pay|need to pay|haven['’]t paid|have not paid|must pay)\b(?!\s+(?:too much|more|for))", re.I)


def mask(text: str) -> str:
    """Blank out what the business sells, keeping every other character in place."""
    return OFFER.sub(lambda m: " " * len(m.group()), text)


def thoughts(sentence: str) -> list[tuple[int, int]]:
    """Start and end of each separate thought, in order, without the joining word."""
    out, start = [], 0
    for m in NEW_THOUGHT.finditer(sentence):
        out.append((start, m.start()))
        start = m.end()
    return [(a, b) for a, b in [*out, (start, len(sentence))] if sentence[a:b].strip()]


def problems(sentence: str) -> list[tuple[int, int, str, str]]:
    """(start, end, team, the owner's words) for each problem, in reading order."""
    if SETTLED.search(sentence):
        return []
    plain, out = mask(sentence), []
    for start, end in thoughts(sentence):
        part, taken = plain[start:end], []
        if OWED.search(part):      # what the owner owes others is never a collection
            continue
        for team, patterns in RULES:
            for pattern in patterns:
                m = pattern.search(part)
                if not m or NEGATED.search(part[:m.start()]) or any(m.start() < t[1] and t[0] < m.end() for t in taken):
                    continue
                taken.append((m.start(), m.end(), team))
                break
        taken.sort()
        # Two problems in one breath: quote each with its own words.
        cut = 0
        for i, (a, b, team) in enumerate(taken):
            stop = len(part)
            if i + 1 < len(taken):
                joins = list(re.finditer(r"\s*,\s*(?:and\s+)?|\s+and\s+", part[b:taken[i + 1][0]], re.I))
                stop, following = (b + joins[-1].start(), b + joins[-1].end()) if joins else (len(part), cut)
            out.append((start + a, start + b, team, sentence[start + cut:start + stop].strip(" ,")))
            if i + 1 < len(taken):
                cut = following
    return out


def unplaced(sentence: str) -> bool:
    """A complaint we could not match to a team. Better to say so than to stay silent."""
    m = COMPLAINT.search(mask(sentence))
    return bool(m and len(sentence.split()) >= 4 and not SETTLED.search(sentence) and not NEGATED.search(sentence[:m.start()])
                and not OWED.search(sentence))


# Trouble that is not a COMPLAINT word: a failure said plainly ("VAT is not filed", "the food arrives cold").
TROUBLE = re.compile(r"\b(?:cold|lost|missing|quit|quits|resign\w*|unpaid|overdue|damaged|spoil\w*|wasted?|complain\w*|refund\w*|never|rarely|seldom|terrible|awful|bad|poor|"
                     r"(?:is|are|was|were|has|have|had|isn['’]t|aren['’]t|hasn['’]t|haven['’]t|get|gets|got)\s+(?:not\s+)?(?:held|rejected|denied|refused|cancel\w*|returned|stuck|blocked|expired|due)|"
                     r"(?:is|are|was|were|has|have|had|isn['’]t|aren['’]t|hasn['’]t|haven['’]t)\s+not\s+\w+ed|(?:don['’]t|do not|doesn['’]t|didn['’]t)\s+\w+|"
                     r"no[- ]?shows?|overbook\w*|double[- ]book\w*|slip\w*|dr[oi]p\w*|fall\w*|falls|dry up|dries up|runs? out|ran out|run out|backlog\w*|incomplete|miss\w*|"
                     r"short|shortage|sometimes short|down|decline\w*|decreas\w*|less|fewer|reject\w*|denied|expire\w*|"
                     r"money back|on credit|udhaar|nahi|nhi|khatam|wapas|galat|delay\w*|behind|overdue|waiting|waits?|unanswered|idle|empty|breakdowns?|outages?|downtime|crash\w*|fail\w*|only|paperwork|manually|by hand|half (?:my|the|our) (?:day|time)|pay(?:s)? me|"
                     r"(?:take|takes|took)\s+\w+\s+(?:days?|weeks?|months?)|after\s+\w+\s+(?:days?|weeks?|months?))\b", re.I)
# Joins two thoughts when both sides have at least two words.
_JOIN = re.compile(r"(?:,\s*(?:and\s+|but\s+)?|\s+(?:and|but|aur|lekin|par)\s+)(?!(?:it|that|this|they|he|she|them)\b)", re.I)
FAILED = re.compile(r"\b(?:is|are|was|were|has|have|isn['’]t|aren['’]t|hasn['’]t|haven['’]t)\s+not\s+\w+ed\b|\b(?:don['’]t|do not|doesn['’]t|never|nobody|no one|can['’]?t|cannot|nahi|nhi|rarely)\b", re.I)


def clauses(sentence: str) -> list[tuple[int, int]]:
    """Start and end of each clause: the separate thoughts, cut again at ', ' / ' and ' / ' but ' when both sides have two words."""
    out = []
    for a, b in thoughts(sentence):
        start = a
        for m in _JOIN.finditer(sentence, a, b):
            if len(sentence[start:m.start()].split()) >= 2 and len(sentence[m.end():b].split()) >= 2:
                out.append((start, m.start()))
                start = m.end()
        out.append((start, b))
    merged = []
    for a, b in (c for c in out if sentence[c[0]:c[1]].strip(" ,")):
        # "The wicks keep drowning and it is a nightmare" is one complaint, not two.
        if merged and re.match(r"(?:it|that|this|they|he|she)\b", sentence[a:b], re.I):
            a = merged.pop()[0]
        merged.append((a, b))
    return merged


def unplaced_clauses(sentence: str, also_found: list[int] = ()) -> list[tuple[str, str]]:
    """(clause, reason) for each clause with no found problem in it. Generous: when in doubt, list it.

    ``also_found`` holds start positions of problems that other finders placed in this sentence."""
    found = problems(sentence) + [(i, i + 1, "", "") for i in also_found]
    if SETTLED.search(sentence):
        return []
    plain, out = mask(sentence), []
    for a, b in clauses(sentence):
        words = sentence[a:b].strip(" ,")
        part = plain[a:b]
        if not part.strip(" ,") or any(a < y and x < b for x, y, _, _ in found) or len(words.split()) < 2:
            continue
        if OWED.search(part) or (NEGATED.search(part) and not FAILED.search(part)):
            continue
        arabic = bool(re.search(r"[\u0600-\u06FF]", words))   # we cannot read it, so we must not call it fine
        complaint = bool(COMPLAINT.search(part))
        if not (complaint or arabic or TROUBLE.search(part)):
            continue
        out.append((words, "only another part of this sentence matched" if found
                    else "looks like a complaint but no team matched" if complaint else "no team matched"))
    return out
