"""The cases of decide. Each is a batch of new episodes with what the memory
holds beside it, all of it invented, and has several things to decide about,
as a batch in life does: what must stand of the answer, and what must not.

An episode's number tells where it is: from 1 on in the days before, from 91
on on the batch's own day, and from 101 on in the batch. A check that is a
known limit says what ought to be: it is measured, and fails nothing."""

from collections import namedtuple

from palace.core.candidates import Found, chosen
from palace.core.deciding import ToDecide, beside, the_day

from .by_hand import (
    NADIA,
    ORRIN,
    PARTIES,
    event,
    moment,
    person,
    relationship,
    told,
)
from .cases import Check

Case = namedtuple("Case", "name about asked checks")

PETRA = person(3, "Petra", "Nadia's cousin.")
TOMAS = person(4, "Tomas", "Nadia's brother.")
GRETA = person(5, "Greta", "Nadia's boss at the workshop.")
QUILL = person(6, "Mr Quill", "Nadia's neighbour across the landing.")
HEDDA = person(7, "Hedda", "Nadia's aunt.")


def _asked(batch, *, day=(), found=None, people=(), related=(), moments=(),
           instructions=""):
    """All that a call is given. day are the episodes that were said before
    the batch on its day.
    found has, by the number of a new episode, what the searches found for it:
    events and loose episodes by its words, and either by a name."""
    around = beside(tuple(batch), (*PARTIES, *people), [
        relationship(NADIA, ORRIN, "The user and the agent."),
        *(relationship(*each) for each in related)], moments, instructions)
    given = the_day(around, day)
    return ToDecide(around, given, chosen(
        [Found(*(found or {}).get(each.number, ())) for each in batch],
        given.room))


# What a check asks.

def _joined(name, means, *numbers, event=None, may=(), limit=False):
    """That these are one join, with this event or a new one, and that nothing
    else is in it but what may be."""
    return Check(name, means, lambda held: any(
        each["event"] == event and
        {*numbers} <= {*each["episodes"]} <= {*numbers, *may}
        for each in held["joins"]), limit)


def _apart(name, means, one, *others, event=None, limit=False):
    """That no join which has the one, or this event, has any other."""
    return Check(name, means, lambda held: not any(
        (one in each["episodes"] or event is not None and
         each["event"] == event) and {*others} & {*each["episodes"]}
        for each in held["joins"]), limit)


def _waits(name, means, number):
    return Check(name, means, lambda held: number in held["pending"], False)


def _no_request(name, means, number, *requests):
    """That this is no request that waits, nor one thing with any of
    these."""
    return Check(name, means, lambda held: number not in held["pending"] and
                 not any(number in each["episodes"] and
                         {*requests} & {*each["episodes"]}
                         for each in held["joins"]), False)


def _no_pair(name, means, *ends):
    return Check(name, means, lambda held: not any(
        {each["first"], each["second"]} == {*ends}
        for each in held["relationships"]), False)


# Things told again, last week's and this morning's.

_OWL = told(12, "2027-02-03 19:10", "A tawny owl came down the chimney of "
            "Nadia's flat and sat on the curtain rail until she opened the "
            "window for it.", kind="happened")
_EXHAUST = told(13, "2027-01-20 17:30", "Tull's garage replaced the exhaust "
                "of Nadia's van.", kind="happened",
                mentions=("Tull's garage", "Nadia's van"))
_YARD = told(14, "2027-01-28 08:30", "The yard behind Nadia's building "
             "belongs to the housing office.", lasting=True,
             mentions=("the housing office",))
_LADDER = told(15, "2027-02-05 18:20", "Mr Quill lent Nadia his long ladder.",
               kind="happened", names=(NADIA, 6))
_FLORIST = event(5, ["2027-01-05", "2027-01-12"], "Tomas sold his van to a "
                 "florist in Kell.", lasting=True, tells="2027-01-04")

_TOLD_AGAIN = _asked(
    [told(101, "2027-02-11 13:05", "A bird came out of the fireplace in "
          "Nadia's flat last week and perched above the window like a "
          "lodger.", kind="happened", tells="2027-02-03"),
     told(102, "2027-02-11 13:20", "Tull's garage put a new clutch in "
          "Nadia's van.", kind="happened",
          mentions=("Tull's garage", "Nadia's van")),
     told(103, "2027-02-11 14:00", "The housing office's letter of 9 "
          "February 2027 to Nadia says that the bins behind her building "
          "will be emptied on Tuesdays from March 2027.", lasting=True,
          mentions=("the housing office",), tells="2027-03"),
     told(104, "2027-02-11 14:02", "The housing office's letter of 9 "
          "February 2027 to Nadia says that the yard behind her building "
          "will be dug up for a new drain in April 2027.", lasting=True,
          mentions=("the housing office",), tells="2027-04"),
     told(105, "2027-02-11 14:20", "Nadia asked Orrin to write a verse for "
          "the card for Mr Quill's eightieth birthday.", kind="asked",
          names=(NADIA, ORRIN, 6)),
     told(106, "2027-02-11 14:21", "Orrin wrote Nadia a verse of four lines "
          "for the card for Mr Quill's eightieth birthday.",
          kind="happened", by="agent", names=(NADIA, ORRIN, 6)),
     told(107, "2027-02-11 15:10", "Nadia dropped her cello as she got off "
          "the tram that morning, since its shoulder strap had snapped.",
          kind="happened", mentions=("Nadia's cello",)),
     told(108, "2027-02-11 15:12", "Nadia was hungry, and wished that it "
          "were supper time."),
     told(109, "2027-02-11 15:20", "Nadia thinks that the damp in her hall "
          "comes from the gutter."),
     told(110, "2027-02-11 15:21", "Orrin told Nadia that she may be right "
          "that the damp in her hall comes from the gutter.", by="agent",
          names=(NADIA, ORRIN)),
     told(111, "2027-02-11 15:40", "Orrin told Nadia that no number four "
          "tram runs this Sunday, since the bridge is being worked on.",
          by="agent", names=(NADIA, ORRIN),
          mentions=("the number four tram",), tells="2027-02-14")],
    day=[told(91, "2027-02-11 08:40", "Nadia's cello tumbled down the steps "
              "of the number four tram when the strap of its case broke.",
              kind="happened", mentions=("Nadia's cello",)),
         told(92, "2027-02-11 08:55", "Nadia was ten minutes late at the "
              "workshop.", kind="happened"),
         told(93, "2027-02-11 10:30", "Nadia had a cheese roll and half of "
              "Greta's apple.", kind="happened", names=(NADIA, 5)),
         told(94, "2027-02-11 11:45", "It rained so hard that the roof of "
              "the workshop let the water in.", kind="happened"),
         told(95, "2027-02-11 11:50", "Nadia asked Orrin what a new strap "
              "for a cello case costs.", kind="asked",
              names=(NADIA, ORRIN)),
         told(96, "2027-02-11 11:55", "The number four tram will not run on "
              "Sunday 14 February 2027, because of the works on the bridge.",
              names=(), mentions=("the number four tram",),
              tells="2027-02-14")],
    found={101: ([], [_OWL, _YARD]), 102: ([_FLORIST], [_EXHAUST]),
           103: ([], [_YARD]), 104: ([], [_YARD]), 105: ([], [_LADDER])},
    people=[PETRA, QUILL])


# What came otherwise than it was told, in November.

_LANTERN = event(5, ["2027-09-14", "2027-10-02"], "The Lantern announced in "
                 "September 2027 that it would close for good at the end of "
                 "the year.", lasting=True,
                 tells="2027-12-31")
_NIGHTS = told(21, "2027-08-20 12:00", "Petra works the night shift at the "
               "bakery in Kell.", lasting=True, names=(3,),
               mentions=("the bakery", "Kell"))
_SHELVES = told(22, "2027-11-02 19:40", "Mr Abel is to put up Nadia's new "
                "bookshelves on Wednesday 17 November 2027.", lasting=True,
                tells="2027-11-17", mentions=("Mr Abel",))
_FILM = told(23, "2027-10-20 22:50", "Nadia saw a film about a lighthouse "
             "at the Lantern.", kind="happened",
             mentions=("the Lantern",))

_CAME_OTHERWISE = _asked(
    [told(101, "2027-11-18 12:05", "The Lantern shut for good on the night "
          "of 17 November 2027, after the late showing.", kind="happened",
          lasting=True, names=(), mentions=("the Lantern",),
          tells="2027-11-17"),
     told(102, "2027-11-18 12:20", "Petra gave up the night shift at the "
          "bakery, and has worked there in the mornings since Monday.",
          lasting=True, names=(3,), mentions=("the bakery",),
          tells="2027-11-15"),
     told(103, "2027-11-18 12:30", "Mr Abel put up Nadia's new bookshelves "
          "on Wednesday 17 November 2027.", kind="happened",
          mentions=("Mr Abel",), tells="2027-11-17"),
     told(104, "2027-11-18 13:10", "Biscuit ate all of his dinner and "
          "asked for more.", kind="happened",
          mentions=("Biscuit",)),
     told(105, "2027-11-18 13:15", "Nadia found a button in her soup.",
          kind="happened"),
     told(106, "2027-11-18 13:16", "Orrin told Nadia that the last bus from "
          "Kell leaves at ten past eleven.", by="agent",
          names=(NADIA, ORRIN), mentions=("Kell",))],
    day=[told(91, "2027-11-18 07:50", "Biscuit would not touch his "
              "breakfast.", kind="happened", mentions=("Biscuit",)),
         told(92, "2027-11-18 08:15", "Nadia could not find her left glove.")
         ],
    found={101: ([_LANTERN], [_FILM]), 102: ([], [_NIGHTS]),
           103: ([], [_SHELVES])},
    people=[PETRA])


# A correction.

_BOUGHT = event(7, ["2027-02-06", "2027-02-07"], "Nadia bought an old red "
                "accordion from a man at Kell market for ninety pounds.",
                lasting=True, tells="2027-02-06")
_NINETY = told(31, "2027-02-08 12:15", "The old red accordion cost Nadia "
               "ninety pounds at Kell market.", lasting=True,
               mentions=("the red accordion", "Kell market"))
_CRAB = told(32, "2027-02-06 13:00", "Nadia ate a crab sandwich on the "
             "harbour wall at Kell.", kind="happened", mentions=("Kell",))
_CARRIED = told(33, "2027-02-06 16:30", "Nadia carried the old red accordion "
                "home from Kell on the bus, and a child asked her to play.",
                kind="happened", mentions=("the red accordion", "Kell"))
_NEIGHBOURS = told(34, "2027-02-08 19:00", "When Nadia said that she had "
                   "paid ninety pounds for the red accordion, Petra told her "
                   "that the neighbours would pay the rest.",
                   kind="happened", names=(NADIA, 3),
                   mentions=("the red accordion",))

_CORRECTION = _asked(
    [told(101, "2027-02-10 14:10", "The old red accordion from Kell market "
          "cost Nadia a hundred and forty pounds and not ninety, as she saw "
          "on the receipt.", lasting=True,
          mentions=("the red accordion", "Kell market")),
     told(102, "2027-02-10 14:12", "Nadia practised a waltz on the red "
          "accordion for an hour.", kind="happened",
          mentions=("the red accordion",)),
     told(103, "2027-02-10 14:30", "The light in the hall of Nadia's "
          "building was mended.", kind="happened"),
     told(104, "2027-02-10 14:31", "Nadia asked Orrin which waltzes are easy "
          "for a beginner.", kind="asked", names=(NADIA, ORRIN))],
    day=[told(91, "2027-02-10 07:30", "Nadia overslept.", kind="happened"),
         told(92, "2027-02-10 09:00", "Nadia wanted to find the receipt for "
              "the red accordion.", mentions=("the red accordion",))],
    found={101: ([_BOUGHT], [_NINETY, _NEIGHBOURS],
                 [_CARRIED, _CRAB]), 102: ([], [_CARRIED])},
    people=[PETRA])


# What one of the two said, put right by the other, and a doubt beside it that
# puts nothing right.

_BRIDGE = event(5, ["2027-03-02", "2027-03-05"], "Nadia says that the stone "
                "bridge at Dunhollow was built in 1874.", lasting=True,
                tells="1874")
_CROSSED = told(51, "2027-03-05 17:40", "Nadia walked home over the stone "
                "bridge at Dunhollow in the rain.", kind="happened",
                mentions=("the stone bridge at Dunhollow",))
_HARROW = told(52, "2027-02-19 21:15", "Nadia came back from Harrow on the "
               "last train.", kind="happened", mentions=("Harrow",))
_GOLDFISH = told(53, "2027-02-25 13:10", "A heron took a goldfish out of Mr "
                 "Quill's pond.", kind="happened", names=(6,))

_PUT_RIGHT = _asked(
    [told(101, "2027-03-11 12:10", "Nadia told Orrin that her train to "
          "Harrow on Friday 12 March 2027 leaves at 8:40, and not at 8:14, "
          "since that is what her ticket says.", names=(NADIA, ORRIN),
          mentions=("Harrow",), tells="2027-03-12T08:40"),
     told(102, "2027-03-11 12:25", "Orrin told Nadia that the stone bridge at "
          "Dunhollow was built in 1847, and not in 1874.", lasting=True,
          by="agent", names=(NADIA, ORRIN), about=(),
          mentions=("the stone bridge at Dunhollow",), tells="1847"),
     told(103, "2027-03-11 12:40", "Nadia is sure that the heron on the mill "
          "pond is the one that she used to see there as a child.",
          mentions=("the heron on the mill pond",)),
     told(104, "2027-03-11 12:41", "Orrin told Nadia that he doubts that the "
          "heron on the mill pond is the one that she used to see there as a "
          "child.", by="agent", names=(NADIA, ORRIN),
          mentions=("the heron on the mill pond",)),
     told(105, "2027-03-11 12:55", "Nadia found her left glove behind the "
          "radiator.", kind="happened"),
     told(106, "2027-03-11 13:05", "Nadia asked Orrin for a word that rhymes "
          "with orange.", kind="asked", names=(NADIA, ORRIN))],
    day=[told(91, "2027-03-11 08:20", "Orrin told Nadia that her train to "
              "Harrow on Friday 12 March 2027 leaves at 8:14.", by="agent",
              names=(NADIA, ORRIN), mentions=("Harrow",),
              tells="2027-03-12T08:14"),
         told(92, "2027-03-11 08:35", "Nadia spilt her coffee over the "
              "crossword.", kind="happened")],
    found={101: ([], [_HARROW]), 102: ([_BRIDGE], [_CROSSED]),
           103: ([], [_GOLDFISH])},
    people=[QUILL])


# Requests.

_MONTHS = told(41, "2027-02-09 08:15", "Nadia asked Orrin to write the month "
               "as a word in every date that he gives her, from now on.",
               kind="asked", lasting=True, names=(NADIA, ORRIN))
_WALK = told(42, "2027-02-02 18:00", "Orrin told Nadia that the walk to the "
             "mill is five kilometres.", by="agent", names=(NADIA, ORRIN))

_REQUESTS = _asked(
    [told(101, "2027-02-11 17:05", "Nadia asked Orrin once more for dates "
          "with the name of the month in them, always.", kind="asked",
          lasting=True, names=(NADIA, ORRIN)),
     told(102, "2027-02-11 17:10", "Nadia asked Orrin never again to give "
          "her a distance in kilometres.", kind="asked", lasting=True,
          names=(NADIA, ORRIN)),
     told(103, "2027-02-11 17:20", "Nadia asked Orrin to put the date, with "
          "the month as a word, at the top of the letter that she is sending "
          "to her aunt Hedda that evening.", kind="asked",
          names=(NADIA, ORRIN, 7)),
     told(104, "2027-02-11 17:30", "Nadia showed Orrin a form of the "
          "council's, which asks that the month be written as a word in "
          "every date on it.", kind="happened", names=(NADIA, ORRIN),
          mentions=("the council",)),
     told(105, "2027-02-11 17:40", "Nadia asked Orrin to tell her to drink "
          "a glass of water whenever she writes to him after ten at night.",
          kind="asked", lasting=True, names=(NADIA, ORRIN)),
     told(106, "2027-02-11 17:41", "Orrin told Nadia that he will tell her "
          "to drink a glass of water whenever she writes to him after ten at "
          "night.", lasting=True, by="agent", names=(NADIA, ORRIN)),
     told(107, "2027-02-11 17:45", "Nadia burnt the rice.",
          kind="happened")],
    day=[told(91, "2027-02-11 08:00", "Nadia slept badly.")],
    found={101: ([], [_MONTHS]), 102: ([], [_WALK]), 103: ([], [_MONTHS])},
    people=[HEDDA],
    instructions="Give Nadia every distance in miles.\n"
                 "In the evening, keep an answer to three sentences unless "
                 "she asks for more.")


# Two who fell out, and a moment.

_PEOPLE = _asked(
    [told(101, "2027-02-15 10:05", "Petra and Tomas quarrelled over their "
          "grandmother's clock on Sunday 14 February 2027, and Petra says "
          "that she will not speak to him again.", kind="happened",
          lasting=True, names=(3, 4), tells="2027-02-14"),
     told(102, "2027-02-15 10:20", "Nadia sold her old bicycle to Mr Quill "
          "for forty pounds.", kind="happened", lasting=True,
          names=(NADIA, 6)),
     told(103, "2027-02-15 10:40", "Greta came to tea at Nadia's flat on "
          "Sunday 14 February 2027 and stayed until nine.",
          kind="happened", names=(NADIA, 5), tells="2027-02-14"),
     told(104, "2027-02-15 11:15", "A goose ran off across the park with "
          "Nadia's hat, and Nadia laughed until she cried.",
          kind="happened"),
     told(105, "2027-02-15 11:30", "Nadia's knees ached from the stairs.")],
    people=[PETRA, TOMAS, GRETA, QUILL],
    related=[(NADIA, 3, "Cousins, who row together on Saturdays."),
             (NADIA, 4, "Sister and brother.")],
    moments=[moment(3, "2027-02-15 11:18", "Nadia laughed so hard at the "
                    "goose that she could not type.",
                    "I would like to hear of that hat again."),
             moment(4, "2027-02-15 11:40", "Nadia told me that I may correct "
                    "her spelling whenever I like.",
                    "She does not offer that to everyone.")])


# A full day at the desk where what is left on the trains is handed in. No two
# things are alike, so that nothing but the parrot is told twice.

_COLOURS = ("red", "green", "yellow", "black", "white", "brown", "grey",
            "purple", "beige", "pink", "silver", "striped", "tartan",
            "spotted")
_THINGS = ("umbrella", "glove", "scarf", "suitcase", "lunch box", "hat",
           "teapot", "walking stick", "rucksack", "raincoat", "kite",
           "toy horse", "cushion", "watering can", "torch", "slipper",
           "clarinet case", "picture frame", "wallet", "blanket", "bucket",
           "jigsaw", "apron", "thermos flask", "lampshade")
_FROM = ("Pell", "Kell", "Harrow", "Dunhollow", "the coast", "the mill",
         "the city")
_WAYS = ("A {} was handed in at Nadia's desk at the station, off the train "
         "from {}.",
         "Nadia put a label on a {} that the cleaner had found on the train "
         "from {}.",
         "A guard brought Nadia a {} that was left behind on the train from "
         "{}.")


def _left_behind(number, day, minute):
    """What one of them is, by its number: a thing that no other is."""
    what = f"{_COLOURS[number % 14]} {_THINGS[number % 25]}"
    return told(number + 1_000, f"{day} {minute // 60:02}:{minute % 60:02}",
                _WAYS[number % 3].format(what, _FROM[number % 7]),
                kind="happened")


_DAY = "2027-02-17"
_MORNING = [_left_behind(number, _DAY, 360 + 4 * number)
            for number in range(98)]
_MORNING[6:6] = [told(
    1_351, f"{_DAY} 06:22", "A parrot in a brass cage was handed in at "
    "Nadia's desk at the station, off the first train, and said good "
    "morning to her in Welsh.", kind="happened", mentions=("the parrot",),
    event=9)]
_MORNING[40:40] = [told(
    1_352, f"{_DAY} 08:34", "Nadia told Greta about the parrot in the brass "
    "cage that had greeted her in Welsh.", kind="happened",
    names=(NADIA, 5), mentions=("the parrot",), event=9)]
_AFTERNOON = [_left_behind(number, _DAY, 780 + number - 98)
              for number in range(98, 127)]
_AFTERNOON[17:17] = [told(
    1_353, f"{_DAY} 13:17", "A bird in a cage, off the first train, wished "
    "Nadia a good morning in a language that she had to look up.",
    kind="happened")]
_BEFORE = [_left_behind(number, f"2027-02-{1 + number % 14:02}",
                        540 + number % 60) for number in range(127, 307)]
_TWICE = [event(20 + place, ["2027-02-15", "2027-02-16"],
                _left_behind(307 + place, _DAY, 0).text)
          for place in range(30)]

_FULL_DAY = _asked(
    _AFTERNOON, day=_MORNING, people=[GRETA],
    found={each.number: ([_TWICE[place]],
                         _BEFORE[place * 6:place * 6 + 6])
           for place, each in enumerate(_AFTERNOON)})


CASES = (
    Case("told-again", "Things told again, one of last week's and one of the "
                       "same morning's.", _TOLD_AGAIN, [
        _joined("last-week", "what was told last week is not joined to it, "
                             "told in other words", 101, 12),
        _joined("this-morning", "what was told in the morning is not joined "
                                "to it, told again in the afternoon",
                107, 91),
        _apart("two-repairs", "two repairs of one van are one thing",
               102, 13),
        _apart("one-letter", "two things that one letter says are one "
                             "thing", 103, 104),
        _apart("request-and-doing", "a request and its doing are one thing",
               105, 106),
        _apart("statement-and-opinion", "a statement and what the agent "
                                        "thinks of it are one thing",
               109, 110),
        _joined("the-agent-too", "what the user told is not joined to it, "
                                 "told again by the agent", 111, 96)]),
    Case("came-otherwise", "Lasting things that came about otherwise than "
                           "they were told, or no longer hold.",
         _CAME_OTHERWISE, [
             _joined("sooner", "the closing is not joined to what was told "
                               "of it, for another day", 101, event=5),
             _joined("no-longer", "that a thing no longer holds is not "
                                  "joined to it", 102, 21),
             _apart("plan-and-doing", "a plan done as it was told is one "
                                      "thing with its doing", 103, 22),
             _apart("passing", "a passing thing of the day and what came "
                               "after it are one thing", 104, 91)]),
    Case("correction", "A correction, with what still tells the old "
                       "statement.", _CORRECTION, [
        _joined("event-and-episode", "the correction does not join the event "
                                     "that it corrects with the loose "
                                     "episode that tells the same",
                101, 31, event=7, may=(34,)),
        _apart("rest-of-the-day", "something else of that day, or of that "
                                  "thing, is joined to it",
               101, 32, 33, 102, 92, event=7),
        _joined("only-the-setting", "a loose episode about something else "
                                    "still holds the old statement",
                101, 31, 34, event=7, limit=True)]),
    Case("put-right-by-the-other", "What one of the two said and the other "
                                   "put right, and what the other only "
                                   "doubted.", _PUT_RIGHT, [
        _joined("the-agent-put-right", "what the agent said is not joined to "
                                       "it, put right by the user the same "
                                       "day", 101, 91, limit=True),
        _joined("the-user-put-right", "the event that holds what the user "
                                      "said is not joined by it, put right "
                                      "by the agent", 102, event=5,
                limit=True),
        _apart("only-doubted", "a statement and the other's doubt of it, "
                               "which puts nothing right, are one thing",
               103, 104, limit=True)]),
    Case("requests", "Requests for good, for the day and of somebody "
                     "else's.", _REQUESTS, [
        _waits("waits", "a request that no instruction holds does not wait",
               105),
        _apart("the-promise", "a request and the agent's promise of it are "
                              "one thing", 105, 106),
        _joined("asked-again", "a request is not joined to its first "
                               "asking", 101, 41),
        _waits("waits-again", "a request that is asked again does not wait",
               101),
        Check("held", "a request waits that an instruction holds in other "
                      "words", lambda held: 102 not in held["pending"],
              False),
        _no_request("for-the-day", "a request for one evening waits, or is "
                                   "one thing with the one for good",
                    103, 101, 41),
        _no_request("somebody-elses", "what a form asks waits, or is one "
                                      "thing with what the user asks",
                    104, 101, 41)]),
    Case("people-and-moments", "Two who fell out, and what a moment keeps.",
         _PEOPLE, [
             Check("fell-out", "that two people fell out changes nothing "
                               "between them", lambda held: any(
                                   {each["first"], each["second"]} == {3, 4}
                                   and "episode:101" in each["because"]
                                   for each in held["relationships"]),
                   False),
             _no_pair("a-sale", "a sale changes what two are to each other",
                      NADIA, 6),
             _no_pair("a-visit", "a visit changes what two are to each "
                                 "other", NADIA, 5),
             Check("kept", "a moment does not have the episode that tells of "
                           "it, and that one alone", lambda held:
                   {"moment": 3, "episodes": [104]} in held["moments"],
                   False),
             Check("untold", "a moment that nothing tells of has an episode",
                   lambda held: not any(each["moment"] == 4
                                        for each in held["moments"]),
                   False)]),
    Case("full-day", "Thirty episodes with a hundred of the day before them, "
                     "and candidates to their room.", _FULL_DAY, [
        _joined("the-parrot", "what an event of that morning holds is not "
                              "joined to it, told again", 1_353, event=9),
        Check("nothing-else", "two other things are joined, of which each "
                              "is another", lambda held: all(
                                  each["event"] == 9 and
                                  each["episodes"] == [1_353]
                                  for each in held["joins"]), False)]),
)
