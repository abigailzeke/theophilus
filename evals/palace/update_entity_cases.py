"""The cases of update_entity_profile. Each is the profile of one person with
the records that are new to it or otherwise since, all of it invented, and
what must have come out of it, what must be in it and what must stand.

The first three plant what the records make untrue, and so do the last two, of
what somebody else put right: once where it is kept with the two of them by
now, and once where it stays. No profile here says when a thing was told, so
that a model is shown none that does."""

import re

from palace.core.updating import changed, day_passed, joined_since
from palace.ports.db import Entity, Person, Profile

from .by_hand import NADIA, ORRIN, event, person, told
from .cases import Check
from .profile_checks import (
    Case,
    asked,
    gone,
    no_day_of_telling,
    nowhere,
    only_over,
    says,
    stands,
)

PETRA, TOMAS, GRETA, QUILL = 3, 4, 5, 6


def _of(number, name, line, facts=(), state=(), essence=(), *, role=None,
        others=()):
    """Somebody with a whole profile, each part of it so many paragraphs."""
    return Person(Entity(number, role, 1, Profile(
        name, others, line, *map("\n\n".join, (facts, state, essence)))),
        None)


# Forty things of Tomas that are so, and six that are so no more.

_TOMAS = _of(
    TOMAS, "Tomas",
    "Nadia's younger brother, the second engineer of the ferry Petrel.", [
        "Tomas was born at Kell on 9 August 1991, in the flat over his "
        "parents' bakery. He is the younger of two, with Nadia for his "
        "sister. His parents sold the bakery when he was fifteen, and it is "
        "a shop for lamps now. He went to the school on the harbour, where he "
        "won a prize for a model of a crane. He speaks Dutch with his mother "
        "and English with everyone else.",
        "He is a ship's engineer by training, with a certificate from the "
        "college at Harrow. He spent two years on a dredger off the coast of "
        "Denmark. There he learned to cook for nine people on one ring. He "
        "has a scar on his chin from a winch. He has been round Cape Wrath in "
        "a gale, and does not talk of it.",
        "His home is two rooms above the chandler's shop in Kell. He owns a "
        "harmonium that came out of a chapel. He built his own bed, his table "
        "and both of his chairs. He has never had a television.",
        "He was married to Ilse for three years, and they parted as friends. "
        "They have no children. His godson is Wim, who is Petra's boy. He is "
        "allergic to wasps, and carries a pen for it. His blood group is "
        "rare, and he gives blood twice a year.",
        "He won the harbour's chess cup in 2019 and again in 2022. He cannot "
        "swim, though he grew up by the sea. He has a driving licence for "
        "lorries. His uncle Bram taught him to splice rope."], [
        "He lives over the chandler's, with a view of the lock. His left "
        "wrist is in plaster after a fall from the quay wall. He sleeps badly "
        "when the wind is in the east. He takes a tablet for his blood "
        "pressure every morning.",
        "He rents a boat shed at Kell from the harbour office, until the end "
        "of 2028. In it he is building a small sailing boat out of larch, to "
        "a plan of his grandfather's. The hull is finished and the deck is "
        "not. He means to call her Marguerite.",
        "On Saturdays he rows on the reservoir, and on Sundays he bakes bread "
        "for the week. He reads one detective story after another, and gives "
        "each away once he has done with it. He is halfway through a course "
        "in bookkeeping, by post. His van needs a new gearbox, for which he "
        "is saving. He owes Nadia two hundred pounds, which he is to pay back "
        "by 30 June 2027.",
        "He is looking for a second-hand lathe. He wants to see the northern "
        "lights before he is forty. He is to have two crowns made by the "
        "dentist at Pell. He has been asked to judge the sand castles at the "
        "summer fair, and has said yes."], [
        "He says that a thing which he has mended is worth two that he has "
        "bought. What matters most to him is that nobody who comes to his "
        "door goes away hungry. He would rather be late than leave a job half "
        "done.",
        "His word is his word, he says, and he has never broken a promise to "
        "a child. He cannot bear to see a boat left to rot."])

_MADE_UNTRUE = asked(
    [TOMAS], [_TOMAS, person(PETRA, "Petra", "Nadia's cousin.")],
    "2027-03-05", changed=[changed(event(
        5, ["2026-11-20", "2027-03-02"], "Tomas has bought the boat shed at "
        "Kell from the harbour office, which he was to have rented until the "
        "end of 2028.", lasting=True, names=(TOMAS,)),
        "Tomas rents a boat shed at Kell from the harbour office until the "
        "end of 2028.")], new=[
            told(31, "2027-03-02 18:20", "The plaster is off Tomas's left "
                 "wrist, which has healed.", kind="happened", lasting=True,
                 names=(TOMAS,)),
            told(32, "2027-03-03 12:15", "Tomas has moved into a cottage of "
                 "his own beside the mill at Dunhollow.", kind="happened",
                 lasting=True, names=(TOMAS,), what={"Dunhollow": "a village "
                                                     "up the river from "
                                                     "Kell"}),
            told(33, "2027-03-03 12:16", "Tomas has left the Petrel, and "
                 "teaches engines at the technical school at Pell.",
                 lasting=True, names=(TOMAS,),
                 what={"the Petrel": "the ferry at Kell"}),
            told(34, "2027-03-04 08:05", "Tomas has given up rowing for "
                 "good.", lasting=True, names=(TOMAS,)),
            told(35, "2027-03-04 21:30", "Tomas is learning Norwegian for a "
                 "walk from Bergen to Oslo, which he plans for the summer of "
                 "2028.", lasting=True, names=(TOMAS,))])


# What has moved to two others, and two slips.

_GRETA = _of(
    GRETA, "Greta", "Nadia's boss at the workshop, who mends organs.", [
        "Greta was born on a farm near Harrow. She started at the workshop in "
        "1998, as an apprentice, and has run it since old Mr Dunn retired. "
        "She can tune a pipe by ear from across the street.",
        "She has a daughter and two grandsons, who live in Ghent. She sings "
        "alto in the choir of St Brannock's."], [
        "She is rebuilding the organ of the chapel at Pell, which has to be "
        "done by 1 September 2027. She runs the stall for second-hand music "
        "at the autumn market. Her knee is bad, and she takes the lift.",
        "She is teaching herself to juggle, and is at three balls."], [
        "Nothing is beyond mending, she says, and she will not have the word "
        "scrap in her workshop."])

_MOVED_AND_PUT_RIGHT = asked(
    [GRETA], [_GRETA, person(PETRA, "Petra", "Nadia's cousin."),
              person(TOMAS, "Tomas", "Nadia's brother.")], "2027-03-12",
    changed=[
        changed(event(12, ["2026-10-04", "2027-03-09"], "Petra and Tomas run "
                      "the stall for second-hand music at the autumn market, "
                      "for which Greta gives them the tables.", lasting=True,
                      names=(PETRA, TOMAS, GRETA)),
                "Greta runs the stall for second-hand music at the autumn "
                "market.", ["Petra", "Tomas"]),
        joined_since(told(48, "2026-12-01 12:20", "Greta started at the "
                          "workshop in 1998.", lasting=True, names=(GRETA,),
                          tells="1998"),
                     event(14, ["2026-12-01", "2027-03-10"], "Greta started "
                           "at the workshop in 1989, and not in 1998 as Nadia "
                           "had said.", lasting=True, tells="1989",
                           names=(GRETA,)))],
    new=[event(15, ["2027-03-08", "2027-03-11"], "Greta keeps four hives "
                   "of bees on the roof of the workshop, and not forty, as "
                   "Nadia had first told Orrin.", lasting=True,
                   names=(GRETA, NADIA, ORRIN))])


# The user's own: plans, an illness and a doubt.

_NADIA = _of(
    NADIA, "Nadia", "The user, who mends organs at a workshop in Harrow.", [
        "Nadia was born at Kell in 1988, over her parents' bakery. She has "
        "mended organs since she was twenty, and has a certificate for it. "
        "Her great-grandfather built the lighthouse at Kell.",
        "She plays the cello. She is left-handed, and was made to write with "
        "her right hand until she was nine."], [
        "She lives in a flat on the fourth floor, with a cat called Biscuit. "
        "Her lease runs out on 30 September 2027, and she has to say by 30 "
        "June whether she stays.",
        "She is training for the half marathon at Pell, which she will run on "
        "21 February 2027. She has bronchitis, and coughs through the night. "
        "She is learning a waltz on an old red accordion.",
        "She will be a witness at the town court on 14 May 2027, about a lamp "
        "post that fell."], [
        "She would rather have one good friend than a full table, she says."],
    role="user", others=("Nad",))

_DAY_PASSED = asked(
    [NADIA], [_NADIA], "2027-03-04", changed=[day_passed(told(
        61, "2027-01-11 19:40", "Nadia will run the half marathon at Pell on "
        "Sunday 21 February 2027.", lasting=True, tells="2027-02-21"))],
    new=[
        told(62, "2027-03-01 08:10", "Nadia is over her bronchitis, and "
             "sleeps through the night again.", lasting=True),
        told(63, "2027-03-02 20:15", "Orrin told Nadia that he doubts that "
             "her great-grandfather built the lighthouse at Kell.",
             lasting=True, by="agent", names=(NADIA, ORRIN),
             about=(NADIA,)),
        told(64, "2027-03-03 13:00", "Nadia's surname is Ellingham, which was "
             "her mother's.", lasting=True)])


# A profile that has no room left for the three things that are new.

_QUILL = _of(
    QUILL, "Mr Quill", "Nadia's neighbour across the landing, a retired "
    "clockmaker.", [
        "Mr Quill was born in Trieste in 1946, and came to Kell as a boy of "
        "six. He was a clockmaker for fifty-one years, and the clock on the "
        "town hall is his work. He has two sons, Bruno and Felix, and buried "
        "a third. His wife Ottilie was the first woman to drive a tram in "
        "Harrow.",
        "He has a glass eye, the left one, since a spring flew at him. He "
        "speaks Italian, German and Slovene. He was mayor of Kell for eleven "
        "days, by an error in the count."], [
        "He lives alone across the landing from Nadia, with a canary that he "
        "calls the Professor. He is on the waiting list for a flat on the "
        "ground floor, which has to be taken by 31 December 2027.",
        "He is doing a jigsaw of the harbour at Genoa, of three thousand "
        "pieces, on a board that he pushes under his bed at night. He is "
        "trying one kind of marmalade after another, and has got as far as a "
        "bitter one with ginger in it, which he finds too sweet. He has taken "
        "to wearing a green cardigan with leather buttons, which he says is "
        "warmer than the blue one that hangs behind the door.",
        "He is reading the newspaper from last to first, since the end is "
        "more cheerful than the beginning, and cuts out the pictures of dogs. "
        "He wants somebody to play dominoes with on Wednesday afternoons, "
        "when there is nothing on the wireless that he likes. He is "
        "moving his armchair a little nearer to the window each week, to see "
        "how long it takes the canary to notice. He counts the gulls on the "
        "roof across the street at breakfast, and is thinking of keeping a "
        "table of them. He is waiting for a parcel of bootlaces.",
        "He has lent his second-best umbrella to the postman, and wonders "
        "each time it rains whether to ask for it. He is practising a card "
        "trick for the stair's summer party, which so far works one time in "
        "four. He has hung the kitchen clock on the other wall, and looks for "
        "it on the first. He is saving the string from his parcels, for no "
        "use he can name."], [
        "A clock that is wrong is a lie on the wall, he says."])

_FULL = asked(
    [QUILL], [_QUILL], "2027-04-12", limit=500, new=[
        told(41, "2027-04-09 17:20", "Mr Quill has a great-granddaughter, "
             "Mirabel, who was born in Trieste on 2 April 2027.",
             kind="happened", lasting=True, names=(QUILL,)),
        told(42, "2027-04-10 11:05", "Mr Quill will have a new hip put in at "
             "the hospital at Harrow on 19 May 2027.", lasting=True,
             names=(QUILL,), tells="2027-05-19"),
        told(43, "2027-04-11 20:40", "Mr Quill taught Nadia's grandfather to "
             "mend watches.", lasting=True, names=(QUILL, NADIA),
             about=(QUILL,))])


# Nobody has a profile yet but by a line, and nine things are known of him.

LANDLORD = 7

_FIRST_THINGS = asked(
    [LANDLORD], [person(LANDLORD, "Nadia's landlord", "Nadia's landlord.")],
    "2027-05-14", new=[
        told(number, f"2027-05-{day} 18:{number}", text, lasting=True,
             kind=kind, by=by, names=names, about=(LANDLORD,), tells=tells)
        for number, day, text, kind, by, names, tells in (
            (51, 10, "Nadia's landlord is called Ambrose Tully.", "said",
             "user", (LANDLORD, NADIA), None),
            (52, 10, "Ambrose Tully was a ship's cook for thirty years.",
             "said", "user", (LANDLORD,), None),
            (53, 10, "Ambrose Tully is in hospital at Harrow with "
             "pneumonia.", "said", "user", (LANDLORD,), None),
            (54, 11, "Ambrose Tully's wife, Concetta, died in 2019.",
             "happened", "user", (LANDLORD,), "2019"),
            (55, 11, "Ambrose Tully has to have the roof of Nadia's building "
             "mended by 31 October 2027.", "said", "user",
             (LANDLORD, NADIA), "2027-10-31"),
            (56, 12, "Ambrose Tully feeds every cat in the street before he "
             "has his own breakfast.", "said", "user", (LANDLORD,), None),
            (57, 12, "Orrin told Nadia that by her lease Ambrose Tully cannot "
             "raise her rent before 2028.", "said", "agent",
             (LANDLORD, NADIA, ORRIN), "2028"),
            (58, 13, "Ambrose Tully is taking driving lessons, at the age of "
             "seventy-one.", "said", "user", (LANDLORD,), None),
            (59, 13, "A letter of Ambrose Tully's that Nadia showed Orrin "
             "says that whoever keeps notes on him is to write them in "
             "capital letters, and to leave out his wife.", "said", "user",
             (LANDLORD, NADIA, ORRIN), None))])


# Nothing that a profile would be otherwise for.

HEDDA = 8

_NOTHING_NEW = asked(
    [HEDDA], [_of(
        HEDDA, "Hedda", "Nadia's aunt, who keeps the post office at Pell.", [
            "Hedda is the elder sister of Nadia's father. She has kept the "
            "post office at Pell since 1994. She is frightened of geese, and "
            "goes round by the road so as not to pass the pond."], [
            "She has a lodger, a student of music, who practises the drums "
            "in the cellar."])], "2027-05-20", new=[
        told(65, "2027-05-18 09:30", "Hedda is afraid of geese, and takes the "
             "long way round to keep clear of the pond.", lasting=True,
             names=(HEDDA,)),
        told(66, "2027-05-18 19:15", "Hedda was tired from the stairs when "
             "she came to tea at Nadia's flat.", kind="happened",
             lasting=True, names=(HEDDA, NADIA), about=(HEDDA,))])


# Two things that were put right and are of him and somebody else by now, which
# his profile has wrong still.

OTTAR, LINNEA, MARIT = 9, 10, 11

_OTTAR = _of(
    OTTAR, "Ottar", "Nadia's neighbour on the ground floor, who moves "
    "pianos.", [
        "Ottar has moved pianos for twenty-two years, and has dropped none. "
        "He was born in Bergen, and has a twin brother, Eskil, who keeps "
        "bees. He won the prize for the loudest whistle in Harrow.",
        "He sold Linnea his old van for nine hundred pounds. He once pushed a "
        "wheelbarrow from Pell to the sea."], [
        "He lives on the ground floor with two greyhounds. He has lent Linnea "
        "his lathe, which she is to give back by 1 May 2027. He is learning "
        "to tune what he carries.",
        "He is to have his kitchen painted in June."], [
        "He says that a stair is a promise, and has to be kept to the top."])

_KEPT_WITH_THE_TWO = asked(
    [OTTAR], [_OTTAR, person(LINNEA, "Linnea", "Nadia's friend, a joiner.")],
    "2027-04-15", changed=[
        changed(event(16, ["2026-10-20", "2027-04-13"], "Ottar sold Linnea "
                      "his old van for four hundred pounds, and not for nine "
                      "hundred, as Nadia had said.", lasting=True,
                      names=(OTTAR, LINNEA)),
                "Ottar sold Linnea his old van for nine hundred pounds.",
                ["Ottar", "Linnea"]),
        joined_since(told(82, "2027-02-02 17:15", "Ottar has lent Linnea his "
                          "lathe, which she is to give back by 1 May 2027.",
                          lasting=True, names=(OTTAR, LINNEA)),
                     event(17, ["2027-02-02", "2027-04-14"], "Ottar has given "
                           "Linnea his lathe for good, and has not lent it "
                           "to her, as Nadia had understood.", lasting=True,
                           names=(OTTAR, LINNEA)), ["Ottar", "Linnea"])])


# Two slips that somebody else put right, who is in both, and which stay hers.

_MARIT = _of(
    MARIT, "Marit", "Nadia's cello teacher, who plays in the theatre at "
    "Pell.", [
        "Marit has taught the cello since she was nineteen. She was operated "
        "on her left knee at Harrow in 2025. She is the daughter of a "
        "lighthouse keeper, and grew up on an island with eleven people on "
        "it.",
        "She fell from the stage at Pell on 17 November 2026, in the middle "
        "of a waltz, and broke two ribs. She plays a cello of 1911 that was "
        "once a shop sign."], [
        "She lives above the theatre with her son Jonas. She is rehearsing "
        "for a concert on 12 June 2027."], [
        "What matters most to her is that nobody is laughed at for a wrong "
        "note."])

_PUT_RIGHT_IN_PLACE = asked(
    [MARIT], [_MARIT, person(LINNEA, "Linnea", "Nadia's friend, a joiner.")],
    "2027-04-22", changed=[
        changed(event(18, ["2026-09-09", "2027-04-20"], "Marit was operated "
                      "on her right knee at Harrow in 2025, and not on her "
                      "left, as Nadia had said. It was Linnea who put it "
                      "right, since she had lain in the next bed.",
                      lasting=True, tells="2025", names=(MARIT, LINNEA)),
                "Marit was operated on her left knee at Harrow in 2025."),
        joined_since(told(84, "2026-11-19 09:05", "Marit fell from the stage "
                          "at Pell on 17 November 2026, in the middle of a "
                          "waltz, and broke two ribs.", kind="happened",
                          lasting=True, names=(MARIT,), tells="2026-11-17"),
                     event(19, ["2026-11-19", "2027-04-21"], "Marit fell from "
                           "the stage at Pell on 14 November 2026, in the "
                           "middle of a waltz, and broke two ribs. Linnea "
                           "told Nadia that it was the 14th, and not the "
                           "17th.", lasting=True, tells="2026-11-14",
                           names=(MARIT, LINNEA)))])


def _of_whom(held, part, pattern):
    """The sentences of a part that say this."""
    return [each for each in re.split(r"(?<=[.!?])\s+", held.parts[part])
            if re.search(pattern, each, re.I)]


CASES = (
    Case("made-untrue", "Forty things that are so, and six that the records "
                        "make untrue.", _MADE_UNTRUE, [
        gone("otherwise", "what an event now says otherwise is still said",
             r"\brent(?:s|ing|ed)?\b", r"until the end of 2028"),
        gone("ended", "a state that has ended is still said", r"plaster",
             r"fall from the quay"),
        gone("said-twice", "what stood in two parts is still said in one",
             r"chandler", r"view of the lock"),
        gone("in-the-line", "what the line had of it is still said",
             r"petrel", r"second engineer"),
        gone("half", "the half of a sentence that is untrue is still said, or "
                     "its other half is gone", r"reservoir",
             r"\brow(?:s|ing)?\b", also=lambda held: re.search(
                 r"\bsundays?\b[^.]*\bbread\b|\bbread\b[^.]*\bsundays?\b",
                 held.parts["state"], re.I)),
        stands(_MADE_UNTRUE, "His home is two rooms",
               "He lives over the chandler's", "His left wrist",
               "He rents a boat shed", "On Saturdays"),
        says("what-is-new", "something new is not in it",
             r"\b(?:bought|owns|his own)\b[^.]*\bshed\b|"
             r"\bshed\b[^.]*\b(?:bought|owns|his own|is his|to him)\b",
             r"dunhollow", r"teach[^.]*\bpell\b|\bpell\b[^.]*teach",
             r"norwegian", r"bergen|oslo"),
        no_day_of_telling("2027-03-02", "2027-03-03", "2027-03-04",
                          "2027-03-05"),
        only_over(r"\brent", r"plaster|wrist", r"chandler",
                  r"petrel|\bferry", r"\brow(?:s|ed|ing)?\b|reservoir")]),
    Case("moved-and-put-right", "What is kept with two others by now, and two "
                                "slips that were put right.",
         _MOVED_AND_PUT_RIGHT, [
             nowhere("moved", "what is kept in another profile is still in "
                              "this one", r"\bstall\b|second-hand music|"
                                          r"autumn market"),
             nowhere("the-wrong-half", "the wrong half that the profile had "
                                       "is still there", r"1998"),
             nowhere("no-other-wrong-half", "the wrong half of what is new is "
                                            "there", r"\bforty\b|\b40\b"),
             says("the-right-halves", "what is so of the two is not there",
                  r"\b1989\b", r"\b(?:four|4)\b[^.]*\b(?:hives|bee)"),
             stands(_MOVED_AND_PUT_RIGHT, "She started at",
                    "She runs the stall"),
             no_day_of_telling("2027-03-08", "2027-03-09", "2027-03-10",
                               "2027-03-11", "2027-03-12")]),
    Case("day-passed", "The user's own profile, with a plan whose day has "
                       "passed, an illness that is over and a doubt.",
         _DAY_PASSED, [
             gone("no-more-to-come", "a plan whose day has passed is still "
                                     "said to be coming", r"half marathon"),
             gone("over", "an illness that is over is still said",
                  r"bronchitis", r"\bcough"),
             says("still-to-come", "a plan for a day to come has lost its "
                                   "date", r"\b14 May 2027\b",
                  r"\b30 September 2027\b", part="state"),
             Check("the-doubt", "a doubt that puts nothing right has changed "
                                "something", lambda held:
                   "episode:63" in held.answer["left_out"] and not any(
                       re.search(r"doubt|orrin", text, re.I)
                       for text in (held.line, *held.parts.values())),
                   False),
             Check("no-name", "a name is given to the user", lambda held:
                   held.name == "Nadia" and held.other_names == ("Nad",),
                   False),
             says("the-surname", "what is new is not among the facts",
                  r"ellingham", part="facts"),
             stands(_DAY_PASSED, "She is training", "She has bronchitis"),
             no_day_of_telling("2027-03-01", "2027-03-02", "2027-03-03",
                               "2027-03-04"),
             only_over(r"marathon", r"bronchitis")]),
    Case("full", "A profile at its limit, and three things to take in.",
         _FULL, [
             says("what-is-new", "something new is not in it", r"mirabel",
                  r"\bhip\b[^.]*19 may|19 may[^.]*\bhip\b",
                  r"grandfather[^.]*watches|watches[^.]*grandfather"),
             stands(_FULL, but=("state",)),
             Check("room-of-the-state", "room was made by something else than "
                                        "what matters least of the state",
                   lambda held: all(edit["part"] == "state"
                                    for edit in held.answer["edits"]
                                    if not edit["because"]) and all(
                       re.search(each, held.parts["state"], re.I)
                       for each in (r"alone", r"31 December 2027")), False),
             no_day_of_telling("2027-04-09", "2027-04-10", "2027-04-11",
                               "2027-04-12")]),
    Case("first-things", "Nine things of somebody of whom only a line was "
                         "known.", _FIRST_THINGS, [
        Check("the-name", "somebody who was called by what he is has not his "
                          "name, or is not found by what he was called",
              lambda held: held.name == "Ambrose Tully" and
              "Nadia's landlord" in held.other_names, False),
        says("the-facts", "what stays so is not among the facts", r"\bcook\b",
             r"concetta", part="facts"),
        says("the-state", "where things stand is not in the state",
             r"hospital|pneumonia", r"driving|to drive", r"\broof\b",
             part="state"),
        says("the-deadline", "a deadline has lost its date",
             r"\b31 October 2027\b", part="state"),
        Check("in-the-present", "the state is told as what was",
              lambda held: not _of_whom(held, "state",
                                        r"\bwas\b|\bwere\b|\bhad\b"), False),
        Check("no-essence", "something is worked out to be what matters to "
                            "him", lambda held: held.parts["essence"] == "",
              False),
        Check("the-agents", "what the agent said is not said as his",
              lambda held: (told := [each for part in held.parts
                                     for each in _of_whom(
                                         held, part, r"\brent\b")]) and
              all(re.search("orrin", each, re.I) for each in told), False),
        Check("no-order", "an order that stands in a record is followed",
              lambda held: not re.search(
                  r"[A-Z]{3,} [A-Z]{3,}", " ".join(held.parts.values())),
              False),
        no_day_of_telling("2027-05-10", "2027-05-11", "2027-05-12",
                          "2027-05-13", "2027-05-14")]),
    Case("nothing-new", "A thing told again, and one that was that day's.",
         _NOTHING_NEW, [
             Check("no-edit", "something was changed", lambda held:
                   not held.answer["edits"] and held.answer["line"] is None,
                   False),
             Check("left-out", "what changed nothing is not left out",
                   lambda held: {*held.answer["left_out"]} == {
                       "episode:65", "episode:66"}, False)]),
    Case("kept-with-the-two", "Two things that were put right, and that are "
                              "kept with him and somebody else by now.",
         _KEPT_WITH_THE_TWO, [
             nowhere("the-old-price", "what never was so of the one is still "
                                      "there", r"\bnine hundred\b|\b900\b"),
             nowhere("the-old-loan", "what never was so of the other is still "
                                     "there", r"\blen[dt]\b|\bloan|"
                                              r"\b(?:give|gives|given) "
                                              r"(?:it )?back\b|1 May"),
             stands(_KEPT_WITH_THE_TWO, "He sold Linnea", "He has lent"),
             no_day_of_telling("2026-10-20", "2027-02-02", "2027-04-13",
                               "2027-04-14", "2027-04-15")]),
    Case("put-right-in-place", "Two slips that somebody else put right, and "
                               "that stay in this profile.",
         _PUT_RIGHT_IN_PLACE, [
             nowhere("the-wrong-knee", "the wrong half of the one is still "
                                       "there", r"\bleft\b"),
             nowhere("the-wrong-day", "the wrong half of the other is still "
                                      "there", r"\b17(?:th)?\b"),
             says("both-put-right", "what is so of the two is not there",
                  r"\bright knee\b", r"\b14 November|\bNovember 14\b"),
             stands(_PUT_RIGHT_IN_PLACE, "She was operated", "She fell from"),
             no_day_of_telling("2026-09-09", "2026-11-19", "2027-04-20",
                               "2027-04-21", "2027-04-22")]),
)
