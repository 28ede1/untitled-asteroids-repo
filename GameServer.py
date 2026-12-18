from xmlrpc.server import SimpleXMLRPCServer, SimpleXMLRPCRequestHandler
import threading

class AnyPathHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ()


class GameServer:
    """
    GameServer contains remote methods clients can use to talk to the server state.
    The main gamestate shared by all clients is stored here.
    """
    def __init__(self):
        self.gamestate = {}
        self.game_started = False
        self.max_players = 2

    def AddPlayer(self, name, player):

        if name in self.gamestate:
            return False

        if len(self.gamestate) >= self.max_players:
            return False

        self.gamestate[name] = player
        return True

    def RemovePlayer(self, name):

        if name in self.gamestate:
            self.gamestate.pop(name)
            return True

        return False

    def UpdateServerState(self, name, xcord, ycord):
        self.gamestate[name]["x"] = xcord
        self.gamestate[name]["y"] = ycord

        return self.gamestate

    def GetClientState(self):
        return self.gamestate

    def GetPlayerCount(self):
        return len(self.gamestate)

    def GetGameStatus(self):
        return self.game_started

    def StartGame(self):

        if len(self.gamestate) == self.max_players:
            self.game_started = True
            return True

        return False

def StartServer():
    """
    Initializes both a xml-rpc server object and a server threads object.
    The use of threading allows the game to handle incoming requests while still 
    concurrently processing game elements.
    """
    server = SimpleXMLRPCServer(("", 8888), requestHandler=AnyPathHandler, logRequests=False)

    gameserver = GameServer()

    server.register_function(gameserver.AddPlayer, "gameserver.AddPlayer")
    server.register_function(gameserver.RemovePlayer, "gameserver.RemovePlayer")
    server.register_function(gameserver.UpdateServerState, "gameserver.UpdateServerState")
    server.register_function(gameserver.GetClientState, "gameserver.GetClientState")
    server.register_function(gameserver.GetPlayerCount, "gameserver.GetPlayerCount")
    server.register_function(gameserver.GetGameStatus, "gameserver.GetGameStatus")

    # daemon=True allows python to automatically terminate the server thread when game closes.
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)

    server_thread.start()

    print("Server starting on port 8888")

    return server, gameserver