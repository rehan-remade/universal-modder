package dev.lethalcraft.client;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.lethalcraft.LethalCraft;
import dev.lethalcraft.WorldBridge;
import java.net.InetSocketAddress;
import org.java_websocket.WebSocket;
import org.java_websocket.drafts.Draft;
import org.java_websocket.exceptions.InvalidDataException;
import org.java_websocket.framing.CloseFrame;
import org.java_websocket.handshake.ClientHandshake;
import org.java_websocket.handshake.ServerHandshakeBuilder;
import org.java_websocket.server.WebSocketServer;

/**
 * The host's connection: a WebSocket server on 127.0.0.1 (port 25690, or -Dlethalcraft.port).
 *
 * <p>This is the guest half of the state channel in docs/CONTRACT.md. The host (the Lethal Company
 * BepInEx plugin) is the client; Minecraft is the server, which keeps the reconnect logic in the host
 * where the game loop already retries.
 *
 * <p>Host to Minecraft (JSON, already in Minecraft coordinates):
 * <ul>
 * <li>{"t":"cam","f":frame,"p":[x,y,z],"r":[yaw,pitch,roll],"fov":vertical degrees,"fp":first person,"pl":[feet x,y,z],"h":body yaw}</li>
 * <li>{"t":"ground","c":[x,z,yBottom,yTop, ...]}: solid columns the host knows about, as barriers</li>
 * <li>{"t":"clear"}: remove the barriers placed so far</li>
 * <li>{"t":"cmd","c":"time set noon"}: a server command</li>
 * <li>{"t":"pin","p":[x,y,z,yaw,pitch,fov]} or {"t":"pin"}: fixed pose / clear (dev aid)</li>
 * </ul>
 * Minecraft to host: {"t":"hello","v":1,"shm":"Local\\LethalCraftFrame","pid":N} on connect.
 */
public final class HostLink extends WebSocketServer {
	private static HostLink instance;

	private HostLink(final int port) {
		super(new InetSocketAddress("127.0.0.1", port));
		this.setReuseAddr(true);
		this.setDaemon(true);
	}

	static void launch() {
		int port = Integer.getInteger("lethalcraft.port", 25690);
		instance = new HostLink(port);
		instance.start();
	}

	/** Send a message to the host, if one is connected. */
	static void send(final String message) {
		HostLink link = instance;
		if (link == null) {
			return;
		}

		for (WebSocket c : link.getConnections()) {
			if (c.isOpen()) {
				c.send(message);
			}
		}
	}

	@Override
	public void onStart() {
		LethalCraft.LOG.info("host link listening on 127.0.0.1:{}", this.getPort());
	}

	/**
	 * 127.0.0.1 doesn't keep web pages out: any page open in the player's browser can open this socket and send
	 * "cmd". Browsers always put an Origin header on the handshake and the host's clients never do, so refuse it.
	 */
	@Override
	public ServerHandshakeBuilder onWebsocketHandshakeReceivedAsServer(final WebSocket conn, final Draft draft, final ClientHandshake request)
		throws InvalidDataException {
		if (request.hasFieldValue("Origin")) {
			LethalCraft.LOG.warn("refused a web page's connection to the host link (Origin: {})", request.getFieldValue("Origin"));
			throw new InvalidDataException(CloseFrame.POLICY_VALIDATION, "web pages can't use this link");
		}

		return super.onWebsocketHandshakeReceivedAsServer(conn, draft, request);
	}

	@Override
	public void onOpen(final WebSocket conn, final ClientHandshake handshake) {
		LethalCraft.LOG.info("host connected from {}", conn.getRemoteSocketAddress());
		// A client that connects and immediately drops (a port probe, a host that restarted) is normal
		// and must not take the link down: guard the send and check the connection is still open.
		try {
			if (conn.isOpen()) {
				JsonObject hello = new JsonObject();
				hello.addProperty("t", "hello");
				hello.addProperty("v", 1);
				hello.addProperty("shm", FrameExporter.NAME);
				hello.addProperty("pid", ProcessHandle.current().pid());
				conn.send(hello.toString());
			}
		} catch (RuntimeException e) {
			LethalCraft.LOG.warn("guest hello not delivered: {}", e.toString());
		}
	}

	@Override
	public void onClose(final WebSocket conn, final int code, final String reason, final boolean remote) {
		LethalCraft.LOG.info("host disconnected ({} {})", code, reason);
	}

	@Override
	public void onMessage(final WebSocket conn, final String message) {
		try {
			JsonObject m = JsonParser.parseString(message).getAsJsonObject();
			switch (m.get("t").getAsString()) {
				case "cam" -> HostState.update(m);
				case "pin" -> {
					if (!m.has("p") || m.get("p").isJsonNull()) {
						HostState.clearPin();
						LethalCraft.LOG.info("pin cleared");
					} else {
						JsonArray p = m.getAsJsonArray("p");
						HostState.pin(
							p.get(0).getAsDouble(), p.get(1).getAsDouble(), p.get(2).getAsDouble(),
							p.get(3).getAsFloat(), p.get(4).getAsFloat(),
							p.size() > 5 ? p.get(5).getAsFloat() : 70.0F);
						LethalCraft.LOG.info("pin set ({},{},{}) yaw {} pitch {}",
							p.get(0).getAsDouble(), p.get(1).getAsDouble(), p.get(2).getAsDouble(),
							p.get(3).getAsFloat(), p.get(4).getAsFloat());
					}
				}
				case "ground" -> WorldBridge.solid(ints(m.getAsJsonArray("c")));
				case "clear" -> WorldBridge.clearSolid();
				case "cmd" -> WorldBridge.command(m.get("c").getAsString());
				default -> LethalCraft.LOG.debug("ignoring host message {}", m.get("t").getAsString());
			}
		} catch (RuntimeException e) {
			LethalCraft.LOG.warn("bad host message {}: {}",
				message.length() > 200 ? message.substring(0, 200) : message, e.toString());
		}
	}

	@Override
	public void onError(final WebSocket conn, final Exception e) {
		// A failed handshake from a bare port probe is routine, and Java-WebSocket reports it here with
		// a full stack per connection. Keep the one-line form so the log stays readable.
		LethalCraft.LOG.warn("host link error: {}", e.toString());
	}

	private static int[] ints(final JsonArray a) {
		int[] out = new int[a.size()];
		for (int i = 0; i < out.length; i++) {
			out[i] = a.get(i).getAsInt();
		}

		return out;
	}
}
