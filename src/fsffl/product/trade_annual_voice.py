"""Optional editorial lines for trade situations established by the report."""
from hashlib import sha256


LINES = {
    "touchdown_run": (
        "Good luck winning the group chat with a pick that hasn't played a down.",
        "The draft picks have a hell of an opening act to follow.",
        "Save the dynasty debate for Tuesday. Sunday had plenty to say.",
        "The trade debate was going fine until he kept scoring.",
        "You can still like both sides. One side has considerably better highlights.",
        "There's a perfectly good long-term argument here. The end zone keeps interrupting it.",
        "The points are in. The defense has asked to reconvene after the rookie draft.",
        "Those picks have a lot to live up to before they've even got names.",
    ),
    "injury_wait": (
        "One side gets to set a lineup. The other gets to set a reminder.",
        "This deal has two clocks. Only one is running this season.",
        "Ask again when both players can put on pads.",
        "Half this trade belongs in next year's edition.",
        "One side can see what it bought on Sunday. The other has to be patient.",
        "Some debates have to wait until training camp.",
        "The immediate return gets first say. The comeback gets the last word.",
        "There's an offseason's worth of argument tucked into this one.",
    ),
    "roster_pressure": (
        "That last roster spot paid rent on the way out.",
        "Even the roster limit got a seat at the negotiating table.",
        "Sometimes the best thing you get in a trade is room to stop making trades.",
        "This is what happens when the bench runs out of bench.",
        "The trades channel did the waivers channel a favor.",
        "Turns out a roster spot can pay for its own going-away party.",
        "Some trades start with a depth chart. This one had an arithmetic problem.",
        "A little waiver cash beats saying goodbye for free.",
    ),
    "premium_pick_haul": (
        "The draft room is going to hear about this receipt for a while.",
        "The seller will have plenty to do when the rookie clock starts.",
        "One player moved. Several future group-chat fights came back.",
        "The buyer gets one name to watch. The seller gets multiple turns at the mic.",
        "If you miss the player, you can always reread the pick list.",
        "This is the kind of return you check twice before you close the app.",
        "The trade was settled in one tap. Good luck settling the argument that fast.",
        "There are enough receipts here to argue about this trade every draft night.",
    ),
    "late_pick_haul": (
        "That's a lot of scouting homework coming back in one deal.",
        "The fun starts later in the rookie draft, after the obvious names are gone.",
        "If one of those later picks hits, we'll never hear the end of it.",
        "The scouting department has some reading to do.",
        "Keep the draft room open. The back half of this deal is the whole point.",
        "Everybody loves their sleepers until the entire return depends on finding one.",
        "The rookie draft has an afterparty, and this deal bought several tickets.",
        "Nobody gets to skip the late-round homework after this one.",
    ),
    "multi_team": (
        "Anything with this many moving parts ought to come with assembly instructions.",
        "Everybody agreeing on a winner would be an unusually quiet response.",
        "The trade notification needed a table of contents.",
        "You could look away for a second and come back to a different roster.",
        "Good luck explaining this one to the owner who checked the app the next morning.",
        "Even the group chat might need a depth chart for this one.",
        "Give everybody a minute to figure out what they actually brought home.",
        "There are enough angles here for everybody to claim the deal was their idea.",
    ),
    "picks_moved_on": (
        "Those picks barely had time to update their mailing address.",
        "The first receipt was only page one.",
        "If you're keeping score, keep the next trade open too.",
        "The picks were still moving while everybody was grading the first deal.",
        "You can argue about this one. Just bring the other receipt.",
        "The trail of trade notifications tells more of the story than either roster does.",
        "The picks made it to the next deal before the debate made it to a verdict.",
        "Anybody doing the bookkeeping deserves waiver priority.",
    ),
    "close_player_swap": (
        "The two players kept it close. The draft pick might get the last laugh.",
        "That's a tight race with a rookie pick riding in the sidecar.",
        "Go ahead and argue about the players. Somebody still has another pick to make.",
        "Sunday nearly called it even. Take it up with the rookie draft.",
        "Flip a coin on the players if you want. Somebody got to keep the coin.",
        "The extra pick has done a lot of work for a guy who hasn't been drafted yet.",
        "The extra pick is going to hear its name a lot when this one comes up.",
        "The narrow gap gives the pick plenty of room to change the story.",
    ),
}


def choose_punchline(cue: str | None, receipt: str, used: set[str]) -> str | None:
    """Stable selection across rerenders, with one use per line in an edition."""
    available = [line for line in LINES.get(cue, ()) if line not in used]
    if not available:
        return None
    line = min(available, key=lambda line: sha256(f"{receipt}:{line}".encode()).digest())
    used.add(line)
    return line
