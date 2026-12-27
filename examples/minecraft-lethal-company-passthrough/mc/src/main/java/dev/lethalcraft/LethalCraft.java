package dev.lethalcraft;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * The guest mod, Minecraft Java 26.3 on Fabric.
 *
 * <p>Minecraft is the guest: Lethal Company (host) owns the camera and the picture's placement;
 * Minecraft owns its own world simulation and exports its rendered layers through Windows shared
 * memory. See docs/CONTRACT.md in the modding project for the cross-process contract.
 */
public class LethalCraft implements ModInitializer {
	public static final String ID = "lethalcraft";
	public static final Logger LOG = LoggerFactory.getLogger(ID);
	/** True while a host game is driving the camera. The integrated server shares this JVM, so both sides read it. */
	public static volatile boolean active;

	@Override
	public void onInitialize() {
		ServerLifecycleEvents.SERVER_STARTED.register(WorldBridge::attach);
		ServerLifecycleEvents.SERVER_STOPPING.register(server -> WorldBridge.detach());
		LOG.info("lethalcraft loaded");
	}
}
