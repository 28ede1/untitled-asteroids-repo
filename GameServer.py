from xmlrpc.server import SimpleXMLRPCServer, SimpleXMLRPCRequestHandler
import threading
import time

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

        # whether or not host has requested to start the server
        self.start_requested = False

        # stores the last time the server heard from the guest
        # used for determining when a guest client disconnected unexpectedly
        self.last_guest_update_time = 0

    def AddPlayer(self, name, player):
        """
        Adds a guest client to be tracked by the server. 
        Since only two players are expected to share the same,
        the server first removes clients who have been unresponsive for a few 
        seconds, before adding a new player.
        """

        self.expire_guest()

        if name in self.gamestate:
            return False

        if len(self.gamestate) >= self.max_players:
            return False

        if name == "Guest":
            self.last_guest_update_time = time.monotonic()

        self.gamestate[name] = player

        return True

    def RemovePlayer(self, name):
        """
        Removes a player from being tracked in the gamestate.
        """
        if name in self.gamestate:
            self.gamestate.pop(name)
            return True

        return False

    def UpdateServerState(self, name, xcord, ycord):
        """
        Disconnects (removes) unresponsive guests, 
        updates the position to the given cords in the gamestate for an active guest.
        """
        self.expire_guest()

        if name == "Guest":
            self.last_guest_update_time = time.monotonic()

        self.gamestate[name]["x"] = xcord
        self.gamestate[name]["y"] = ycord

        return self.gamestate

    def GetGameState(self):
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
    
    def expire_guest(self): 
        """
        Essentially disconnects connected clients who have not sent responses
        for more than 5 seconds.
        """
        if "Guest" in self.gamestate:

            if time.monotonic() - self.last_guest_update_time > 5:
                self.RemovePlayer("Guest")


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
    server.register_function(gameserver.GetGameState, "gameserver.GetGameState")
    server.register_function(gameserver.GetPlayerCount, "gameserver.GetPlayerCount")
    server.register_function(gameserver.GetGameStatus, "gameserver.GetGameStatus")

    # daemon=True allows python to automatically terminate the server thread when game closes.
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)

    server_thread.start()

    print("Server starting on port 8888")

    return server, gameserver