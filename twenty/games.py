import threading
import uuid

from langgraph.checkpoint.memory import InMemorySaver

from twenty import rules
from twenty.graph import build_graph

class Store:
    def __init__(self, *, practice: bool = False):
        self.graph = build_graph(InMemorySaver())
        self.practice = practice
        self.secrets: dict[str,str]={}
        self.locks: dict[str, threading.Lock]={}
        self.latest_id: str |None =None

    def create(self,secret_id:str |None =None):
        if secret_id is None:
            secret_id = rules.pick_secret()
        if secret_id not in rules.BY_ID:
            raise rules.BadMove("Unknown secret.")
        game_id = uuid.uuid4().hex
        self.secrets[game_id] = secret_id
        self.locks[game_id] = threading.Lock()
        self.latest_id = game_id
        return game_id

    def state(self, game_id:str):
        return self.graph.get_state({"configurable":{"thread_id":game_id}}).values

    def check(self, game_id:str, turn:dict):
        rules.check_move(self.state(game_id), turn)

    def play(self, game_id:str ,turn:dict):
        with self.locks[game_id]:
            self.check(game_id, turn)
            move = rules.clean_move(turn)
            self.graph.invoke(
                {"turn": move, "secret_id": self.secrets[game_id], "practice": self.practice},
                {"configurable": {"thread_id": game_id}},
            )
            return self.view(game_id)

    def view(self,game_id:str):
        values= self.state(game_id)
        secret= rules.BY_ID[self.secrets[game_id]]
        status= values.get("status","playing")
        used= values.get("used",0)
        return {"id":game_id, "category":secret["category"], "history":values.get("history",[]),
                "used":used, "max":rules.MAX_QUESTIONS, "status": status,
                "hint_ready": status=="playing" and used >=rules.HINT_AFTER and not values.get("hinted"),
                "answer":secret["name"] if status != "playing" else None}

def practice() -> None:
    store = Store(practice=True)
    game_id = store.create()
    view = store.view(game_id)
    print(f"Twenty Questions practice. Category: {view['category']}.")
    print("Enter 'ask <question>', 'guess <answer>', 'hint', or 'quit'.")
    while view["status"] == "playing":
        try:
            command = input(f"[{view['used']}/{view['max']}]> ").strip().split(maxsplit=1)
        except (EOFError, KeyboardInterrupt):
            break
        if not command:
            continue
        action, *text = command
        if action.lower() == "quit":
            break
        previous = len(view["history"])
        try:
            view = store.play(game_id, {"action": action.lower(), "text": " ".join(text)})
        except rules.BadMove as error:
            print(error)
            continue
        for entry in view["history"][previous:]:
            if entry["who"] == "host":
                print(entry["text"])

if __name__ == "__main__":
    practice()
