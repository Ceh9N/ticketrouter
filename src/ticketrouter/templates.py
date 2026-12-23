"""Ticket templates for the synthetic data set.

Every template belongs to exactly one split. A model is therefore tested on
wording it has never seen, as with real new tickets.

Syntax: {a|b|c} picks one option, options may be empty and may hold slots.
Slots: {order} {product} {product2} {days} {amount} {amount2} {weekday} {size}.
The rules for which queue a ticket belongs to are in docs/DATA.md.
"""

TEMPLATES: dict[str, dict[str, list[str]]] = {
    "delivery": {
        "train": [
            "{order} {still hasn't arrived|has not arrived yet|is still not here}. "
            "{It was due on {weekday}|Tracking said {weekday}}. Where is it?",
            "The courier {never showed up|did not come} {during|in} my delivery {slot|window} "
            "{today|yesterday}. {Can you rebook it|What happens now}?",
            "Tracking for {order} {has not updated|shows the same status} for {days} days.",
            "{Can I|Is it possible to} change the delivery address for {order}? {I'll be at work|I moved last week}.",
            "The parcel was left {outside|at the neighbours|in the hallway} {and I can't find it|without a note}.",
            "{Will the {package|parcel} arrive|Is the {package|parcel} going to arrive} before {weekday}? "
            "{I need the {product} for a trip|It's a gift}.",
        ],
        "validation": [
            "{The driver|Your delivery guy} {rang once and left|left after a minute}, "
            "{I was home|I was at the door}. {Now I have to wait again|Please send it again}.",
            "{Still waiting|Still no sign of the parcel} {days} days after ordering the {product}. "
            "{Status says shipped|It says shipped} but nothing came.",
        ],
        "test": [
            "Could you {deliver|bring} {order} {in the evening|after 6pm} instead? "
            "{Nobody is home in the morning|I work mornings}.",
            "Only {part|half} of {order} {arrived|came}. {The {product} is missing|One box is missing}.",
        ],
    },
    "returns": {
        "train": [
            "I {want|would like} to return the {product} from {order}. "
            "{It doesn't fit|It's not what I expected|I changed my mind}.",
            "The {product} {arrived damaged|came broken|has a crack}. {I'd like|Can I get} a replacement.",
            "{How do I|How can I} {send back|return} {an item|the {product}}? "
            "{I can't find the return form|The return page is confusing}.",
            "I received the wrong {size|colour|model} of {product}. {Can I exchange it|I need to swap it}.",
            "{Do I have to|Do I need to} pay for return shipping on {order}?",
            "The {product} stopped working after {days} days. {Is it still under warranty|Can I return it}?",
        ],
        "validation": [
            "{Can I|Could I} {swap|exchange} the {product} for a different {size|colour}? {Not used|Still in the box}.",
            "{I sent|I posted} the {product} back {days} days ago. "
            "Has the return {been received|arrived at your warehouse}?",
        ],
        "test": [
            "The {product} {looks|is} {nothing like the photos|much smaller than described}, "
            "{I'm sending it back|I want to send it back}.",
            "{Please|Could you} {arrange|book} a pickup for the {product} I'm returning. "
            "{The box is too big for the post office|I don't have a printer for the label}.",
        ],
    },
    "billing": {
        "train": [
            "I was charged {twice|two times} for {order}. {Please refund the extra payment|Can you fix this}?",
            "{Can I get|Please send me} an invoice for {order} {with my company details|for my accountant}.",
            "My card was {declined|rejected} at checkout {but the money left my account|although it has funds}.",
            "I returned the {product} {days} days ago and {still haven't got|have not received} my refund.",
            "{Why was I|I was} charged {amount} {when the site said|instead of} {amount2}{?|.}",
            "{Can I|Is it possible to} pay {by bank transfer|with PayPal|in instalments}?",
        ],
        "validation": [
            "The {discount|promo} code {wasn't applied|didn't apply} to my payment for {order}, "
            "{I paid full price|please refund the difference}.",
            "There is {an unknown|a strange} {charge|payment} of {amount} on my {card|bank statement} from you.",
        ],
        "test": [
            "{My|The} receipt for {order} shows the wrong {VAT|tax} amount. "
            "{Can you correct it|I need a corrected one}.",
            "{When|How soon} will the money {for the cancelled order|from {order}} be back on my card?",
        ],
    },
    "account": {
        "train": [
            "I {forgot|can't remember} my password and the reset email {never arrives|doesn't come}.",
            "{How do I|Can I} change the email address on my account?",
            "{Please|I want to} delete my account and {all my data|my details}.",
            "I {can't|cannot} {log in|sign in}, it says {my password is wrong|the account is locked}.",
            "{Please stop|How do I stop} the {newsletter|marketing emails}. {I never signed up|Too many emails}.",
            "{Someone|Somebody} {changed|tried to change} my account details. {I didn't do this|Is my account safe}?",
        ],
        "validation": [
            "The verification code {doesn't arrive|never comes} {by SMS|on my phone} "
            "so I can't {get into|access} my account.",
            "{Can I|How do I} merge my two accounts? {I used a different email|I have one from before}.",
        ],
        "test": [
            "{I'd like to|Please} update my phone number and {saved address|default address} "
            "{in my profile|on the account}.",
            "{My account shows|I see} {orders that aren't mine|someone else's name} "
            "{in my profile|in my order history}.",
        ],
    },
    "product": {
        "train": [
            "{Is|Will} the {product} {back in stock|available again} {soon|this month}?",
            "{Does|Will} the {product} {come with|include} {a charger|batteries|a case}?",
            "{What are the|Can you tell me the} dimensions of the {product}?",
            "Is the {product} {suitable for|safe for} {kids|outdoor use|a dishwasher}?",
            "{Which|What} size {should I order|would you recommend} for the {product}? I'm usually a {size}.",
            "{Is|Are} the {product} made of {real leather|cotton|plastic}?",
        ],
        "validation": [
            "{What's|What is} the difference between the {product} and the {product2}?",
            "{Do you|Will you} {sell|stock} {spare parts|refills} for the {product}?",
        ],
        "test": [
            "{How long|How many years} {is the warranty|does the guarantee last} on the {product}?",
            "{Can|Could} you {recommend|suggest} a {product} {for a small kitchen|for beginners|under {amount}}?",
        ],
    },
    "technical": {
        "train": [
            "The app {crashes|closes} {every time|whenever} I open {my basket|the checkout}.",
            "{Your|The} website {shows|gives} an error {when I click|after I press} {pay|place order}.",
            "{Pages|The site} {won't load|keep loading forever} on my {phone|laptop}.",
            "{I can't|Unable to} add {items|the {product}} to the basket, {the button does nothing|nothing happens}.",
            "{After the update|Since yesterday} the app {is stuck on a blank screen|freezes on start}.",
            "{Search|The search bar} {returns nothing|shows no results} even for {product}.",
        ],
        "validation": [
            "{Images|Product photos} {are not showing|don't load} {in the app|on the website}.",
            "{I get|There's} {a 500 error|an error code} {on the order page|when I open my orders}.",
        ],
        "test": [
            "The app {logs me out|signs me out} every {few minutes|time I switch apps}.",
            "{Notifications|Push messages} {come|arrive} {twice|in the wrong language|hours late}.",
        ],
    },
}

# A second, shorter request added to some tickets. The label stays with the
# main request, as an agent would route the ticket by its first question.
ASIDES: dict[str, list[str]] = {
    "delivery": ["Also, my last delivery was late too.", "And the tracking link does not work."],
    "returns": ["I also want to return the {product}.", "And how long do I have to return things?"],
    "billing": ["Also, I still need an invoice.", "And please check my last payment."],
    "account": ["Also, my password reset did not work.", "And please update my email."],
    "product": ["Is the {product} also available in black?", "Do you also sell the {product}?"],
    "technical": ["The app is also very slow.", "And the website keeps logging me out."],
}

OPENERS = ["", "", "Hi,", "Hello,", "Hi there,", "Good morning,", "Dear support,", "Hey,"]
CLOSERS = ["", "", "Thanks.", "Thank you!", "Regards", "Please help.", "Cheers", "Thanks in advance."]

PRODUCTS = [
    "coffee grinder",
    "rain jacket",
    "desk lamp",
    "yoga mat",
    "blender",
    "rice cooker",
    "phone case",
    "kettle",
    "backpack",
    "duvet cover",
    "office chair",
    "bike helmet",
    "toaster",
    "winter coat",
    "water bottle",
    "frying pan",
]
SIZES = ["S", "M", "L", "XL", "38", "42", "44"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
