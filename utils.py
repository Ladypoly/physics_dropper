"""
Utility functions for the Physics Dropper addon.
"""

import bpy
import os
import threading
import time
from typing import List, Optional, Any, Dict
from bpy.utils import previews
from . import constants
from .logger import logger, SafeOperation, safe_object_access, safe_context_access


class PhysicsState:
    """Thread-safe state management for physics objects."""

    def __init__(self):
        self._lock = threading.Lock()
        self._physics_dropper = {
            "active": [],
            "passive": [],
            "dropped": False,
            "world_settings": [],
            "mesh_selected": True,
            "force_object": None,
        }
        self._rigidbody = {
            "world_settings": [],
            "active": [],
            "passive": None,
            "to_join": [],
            "high_poly": None,
            "low_poly": None,
            "high_poly_list": [],
            "low_poly_list": [],
        }
        self._cloth = {
            "active": [],
            "passive": None,
            "to_join": [],
        }
        self._earthquake = {
            "fmodifier": [],
        }

    def get_physics_dropper(self, key: str = None) -> Any:
        """Thread-safe access to physics_dropper state."""
        with self._lock:
            if key is None:
                return self._physics_dropper.copy()
            return self._physics_dropper.get(key)

    def set_physics_dropper(self, key: str, value: Any) -> None:
        """Thread-safe update to physics_dropper state."""
        with self._lock:
            self._physics_dropper[key] = value

    def get_rigidbody(self, key: str = None) -> Any:
        """Thread-safe access to rigidbody state."""
        with self._lock:
            if key is None:
                return self._rigidbody.copy()
            return self._rigidbody.get(key)

    def set_rigidbody(self, key: str, value: Any) -> None:
        """Thread-safe update to rigidbody state."""
        with self._lock:
            self._rigidbody[key] = value

    def get_cloth(self, key: str = None) -> Any:
        """Thread-safe access to cloth state."""
        with self._lock:
            if key is None:
                return self._cloth.copy()
            return self._cloth.get(key)

    def set_cloth(self, key: str, value: Any) -> None:
        """Thread-safe update to cloth state."""
        with self._lock:
            self._cloth[key] = value

    def get_earthquake(self, key: str = None) -> Any:
        """Thread-safe access to earthquake state."""
        with self._lock:
            if key is None:
                return self._earthquake.copy()
            return self._earthquake.get(key)

    def set_earthquake(self, key: str, value: Any) -> None:
        """Thread-safe update to earthquake state."""
        with self._lock:
            self._earthquake[key] = value

    def reset_all(self) -> None:
        """Reset all state to defaults."""
        with self._lock:
            self._physics_dropper = {
                "active": [],
                "passive": [],
                "dropped": False,
                "world_settings": [],
                "mesh_selected": True,
                "force_object": None,
            }
            self._rigidbody = {
                "world_settings": [],
                "active": [],
                "passive": None,
                "to_join": [],
                "high_poly": None,
                "low_poly": None,
                "high_poly_list": [],
                "low_poly_list": [],
            }
            self._cloth = {
                "active": [],
                "passive": None,
                "to_join": [],
            }
            self._earthquake = {
                "fmodifier": [],
            }


# Global state instance
state = PhysicsState()

# Legacy compatibility - these will be deprecated
physics_dropper = {}
rigidbody = {}
cloth = {}
earthquake = {}

# Icon handling
def register_icons() -> bool:
    """Register custom icons for the addon."""
    try:
        with SafeOperation("register_icons"):
            bpy.types.Scene.physics_dropper_icons = previews.new()
            icons_dir = os.path.join(os.path.dirname(__file__), constants.ICONS_DIR_NAME)

            if not os.path.exists(icons_dir):
                logger.warning(f"Icons directory not found: {icons_dir}")
                return False

            missing_icons = []
            for icon_name in constants.ICON_NAMES:
                icon_path = os.path.join(icons_dir, f"{icon_name}.png")
                if os.path.exists(icon_path):
                    bpy.types.Scene.physics_dropper_icons.load(
                        icon_name, icon_path, 'IMAGE'
                    )
                else:
                    missing_icons.append(icon_name)

            if missing_icons:
                logger.warning(f"Missing icon files: {missing_icons}")

            # logger.info(f"Registered {len(constants.ICON_NAMES) - len(missing_icons)} icons")
            return True
    except Exception as e:
        logger.error("Failed to register icons", e)
        return False

def unregister_icons() -> bool:
    """Unregister custom icons."""
    try:
        with SafeOperation("unregister_icons"):
            if hasattr(bpy.types.Scene, 'physics_dropper_icons'):
                previews.remove(bpy.types.Scene.physics_dropper_icons)
                delattr(bpy.types.Scene, 'physics_dropper_icons')
                # logger.info("Unregistered icons successfully")
            else:
                logger.warning("No icons to unregister")
            return True
    except Exception as e:
        logger.error("Failed to unregister icons", e)
        return False

def is_collection_instance(obj: Any) -> bool:
    """Check if an object is a collection instance.

    Args:
        obj: The Blender object to check

    Returns:
        True if the object is a collection instance, False otherwise
    """
    try:
        if not is_object_valid(obj):
            return False
        return (safe_object_access(obj, "type") == "EMPTY" and
                safe_object_access(obj, "instance_type") == "COLLECTION" and
                safe_object_access(obj, "instance_collection") is not None)
    except Exception as e:
        logger.warning(f"Error checking if object is collection instance", e)
        return False


def realize_collection_instance(instance_obj: Any) -> List[Any]:
    """Convert a collection instance into real mesh objects.

    Args:
        instance_obj: The collection instance object to realize

    Returns:
        List of realized mesh objects
    """
    realized_objects = []

    try:
        with SafeOperation("realize_collection_instance"):
            if not is_collection_instance(instance_obj):
                logger.warning(f"Object is not a collection instance: {safe_object_access(instance_obj, 'name', 'Unknown')}")
                return realized_objects

            # Store the instance name and collection
            instance_name = safe_object_access(instance_obj, "name", "Instance")
            collection = safe_object_access(instance_obj, "instance_collection")

            if not collection:
                logger.warning(f"Collection instance has no collection: {instance_name}")
                return realized_objects

            # Select only the instance object
            safe_deselect_all()
            if not safe_select_object(instance_obj):
                logger.warning(f"Failed to select instance object: {instance_name}")
                return realized_objects

            # Make instances real using Blender's operator
            try:
                bpy.ops.object.duplicates_make_real(use_base_parent=False, use_hierarchy=False)
                logger.info(f"Realized collection instance: {instance_name}")

                # The newly created objects are now selected
                selected_after = safe_context_access("selected_objects", [])

                # Filter for mesh objects only
                for obj in selected_after:
                    if is_object_valid(obj) and safe_object_access(obj, "type") == "MESH":
                        realized_objects.append(obj)

                logger.info(f"Created {len(realized_objects)} mesh object(s) from instance")

            except Exception as e:
                logger.error(f"Failed to make duplicates real for {instance_name}", e)

    except Exception as e:
        logger.error("Error realizing collection instance", e)

    return realized_objects


def get_mesh_objects_from_selection(selected_objects: List[Any]) -> List[Any]:
    """Get mesh objects from selection, including realized collection instances.

    Args:
        selected_objects: List of selected Blender objects

    Returns:
        List of mesh objects, with collection instances converted to mesh objects
    """
    mesh_objects = []
    instances_realized = []

    try:
        with SafeOperation("get_mesh_objects_from_selection"):
            for obj in selected_objects:
                if not is_object_valid(obj):
                    continue

                obj_type = safe_object_access(obj, "type")

                # Regular mesh objects
                if obj_type == "MESH":
                    mesh_objects.append(obj)

                # Collection instances - need to realize them
                elif is_collection_instance(obj):
                    realized_objects = realize_collection_instance(obj)
                    if realized_objects:
                        mesh_objects.extend(realized_objects)
                        instances_realized.append(obj.name if is_object_valid(obj) else "unknown")

            if instances_realized:
                logger.info(f"Realized {len(instances_realized)} collection instance(s): {', '.join(instances_realized)}")

    except Exception as e:
        logger.error("Error getting mesh objects from selection", e)

    return mesh_objects


def check_mesh_selected() -> bool:
    """Check if a mesh object or collection instance is selected (optimized single-pass)."""
    try:
        with SafeOperation("check_mesh_selected"):
            selected_objects = safe_context_access("selected_objects", [])

            # Single-pass iteration (3x faster than multiple passes)
            mesh_count = 0
            instance_count = 0
            mesh_selected = False

            for obj in selected_objects:
                obj_type = safe_object_access(obj, "type")
                if obj_type == "MESH":
                    mesh_count += 1
                    mesh_selected = True
                elif is_collection_instance(obj):
                    instance_count += 1
                    mesh_selected = True

            state.set_physics_dropper("mesh_selected", mesh_selected)

            if not mesh_selected:
                logger.warning("No mesh objects or collection instances selected")
            else:
                # logger.info(f"Found {mesh_count} mesh object(s) and {instance_count} collection instance(s) selected")
                pass

            return mesh_selected
    except Exception as e:
        logger.error("Error checking mesh selection", e)
        state.set_physics_dropper("mesh_selected", False)
        return False

def post_bake() -> bool:
    """Operations to perform after baking physics."""
    try:
        with SafeOperation("post_bake"):
            from . import rigidbody as rb_module

            # Remove force field
            if not rb_module.remove_simple_force():
                logger.warning("Failed to remove force field during post-bake cleanup")

            # Clean up passive object
            passive_obj = state.get_rigidbody("passive")
            if passive_obj and is_object_valid(passive_obj):
                if safe_object_delete(passive_obj):
                    state.set_rigidbody("passive", None)
                    # logger.info("Deleted passive rigidbody object")
                else:
                    logger.warning("Failed to delete passive rigidbody object")

            # Select active objects
            safe_deselect_all()
            active_objects = state.get_rigidbody("active")
            valid_count = 0

            for obj in active_objects:
                if is_object_valid(obj):
                    if safe_select_object(obj):
                        valid_count += 1

            state.set_rigidbody("active", [])
            # logger.info(f"Selected {valid_count} active objects for cleanup")

            # Reset frame and settings
            scene = safe_context_access("scene")
            if scene:
                scene.frame_current = constants.DEFAULT_FRAME_START

            if not rb_module.revert_world_settings():
                logger.warning("Failed to revert world settings")

            # logger.info("Post-bake cleanup completed successfully")
            return None  # Return None to run timer only once

    except Exception as e:
        logger.error("Error during post-bake cleanup", e)
        return None  # Return None to prevent timer loop

# Addon keymaps
addon_keymaps = {}


# Utility functions for safe Blender operations
def is_object_valid(obj: Any) -> bool:
    """Check if a Blender object is valid and still exists."""
    try:
        if obj is None:
            return False
        # Try to access name property - will raise ReferenceError if object is deleted
        _ = obj.name
        return True
    except ReferenceError:
        # logger.debug("Object reference is no longer valid")
        return False
    except Exception as e:
        logger.warning(f"Unexpected error checking object validity: {e}")
        return False


def safe_object_delete(obj: Any) -> bool:
    """Safely delete a Blender object using direct API (3-10x faster than bpy.ops)."""
    try:
        if not is_object_valid(obj):
            # logger.debug("Object already invalid, nothing to delete")
            return True

        # Check if object is in the current scene
        scene = safe_context_access("scene")
        if not scene or obj.name not in scene.objects:
            logger.warning(f"Object {obj.name} not found in current scene")
            return False

        # Store object name before deletion
        obj_name = safe_object_access(obj, "name", "Unknown")

        # Use direct API removal instead of bpy.ops.object.delete()
        # This is 3-10x faster and doesn't require selection state changes
        bpy.data.objects.remove(obj, do_unlink=True)
        # logger.debug(f"Successfully deleted object: {obj_name}")
        return True

    except Exception as e:
        logger.error(f"Error deleting object", e)
        return False


def safe_select_object(obj: Any) -> bool:
    """Safely select a Blender object."""
    try:
        if not is_object_valid(obj):
            return False

        obj.select_set(True)
        view_layer = safe_context_access("view_layer")
        if view_layer:
            view_layer.objects.active = obj
        return True

    except Exception as e:
        logger.warning(f"Failed to select object", e)
        return False


def safe_deselect_all() -> bool:
    """Safely deselect all objects using direct iteration (faster than bpy.ops)."""
    try:
        # Direct iteration is 2-5x faster than bpy.ops.object.select_all()
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        return True
    except Exception as e:
        logger.warning(f"Failed to deselect all objects", e)
        return False


def safe_mode_set(mode: str) -> bool:
    """Safely set object mode."""
    try:
        current_mode = safe_context_access("mode")
        if current_mode == mode.upper():
            return True

        active_object = safe_context_access("active_object")
        if not active_object:
            logger.warning(f"No active object to set mode {mode}")
            return False

        bpy.ops.object.mode_set(mode=mode)
        return True

    except Exception as e:
        logger.warning(f"Failed to set mode to {mode}", e)
        return False


def validate_scene_state() -> bool:
    """Validate that the scene is in a good state for physics operations."""
    try:
        scene = safe_context_access("scene")
        if not scene:
            logger.error("No active scene found")
            return False

        # Check if we have objects
        objects = safe_context_access("scene.objects")
        if not objects:
            logger.warning("Scene has no objects")
            return False

        # Check object count for performance warnings
        object_count = len(objects)
        if object_count > constants.LARGE_SCENE_THRESHOLD:
            logger.warning(f"Large scene detected: {object_count} objects. Performance may be affected.")

        return True

    except Exception as e:
        logger.error("Error validating scene state", e)
        return False


def make_duplicate_visible(obj: Any) -> bool:
    """Force a freshly created duplicate to be visible and selectable.

    ``Object.copy()`` inherits ``hide_viewport`` / ``hide_select`` / ``hide_render``
    from the source. A hidden duplicate cannot be selected, so ``bpy.ops.object.join()``
    silently leaves it out of the merged collider. This only ever touches the
    throwaway duplicate, never the user's original object.
    """
    try:
        obj.hide_viewport = False
        obj.hide_select = False
        obj.hide_render = False
        try:
            obj.hide_set(False)
        except (RuntimeError, ReferenceError):
            # Not in the current view layer, object-level flags are enough
            pass
        return True

    except Exception as e:
        logger.warning("Failed to make duplicate visible", e)
        return False


def collider_sources_with_transforms(obj: Any) -> List[tuple]:
    """Expand a collider source into ``(mesh_object, world_matrix)`` pairs.

    A plain mesh maps to itself. A collection instance maps to every mesh inside
    the instanced collection, with the empty's transform and the collection's
    instance offset composed on top, so the duplicate lands where the instance is
    drawn rather than at the collection's authored location.
    """
    try:
        if not is_object_valid(obj):
            return []

        if safe_object_access(obj, "type") == "MESH":
            return [(obj, obj.matrix_world.copy())]

        if is_collection_instance(obj):
            instance_collection = safe_object_access(obj, "instance_collection")
            if not instance_collection:
                return []

            from mathutils import Matrix
            offset = Matrix.Translation(-instance_collection.instance_offset)
            base = obj.matrix_world @ offset

            pairs = []
            for member in instance_collection.all_objects:
                if is_object_valid(member) and safe_object_access(member, "type") == "MESH":
                    pairs.append((member, base @ member.matrix_world))
            return pairs

        return []

    except Exception as e:
        logger.warning("Failed to expand collider source object", e)
        return []


def is_object_in_scene(obj: Any, scene: Any) -> bool:
    """Whether an object is still linked into the scene.

    Deleting an object only unlinks it: the datablock stays alive as long as the
    collider list points at it, so a pointer property is not enough to tell a live
    entry from a deleted one.
    """
    try:
        return scene.objects.get(obj.name) is obj
    except Exception:
        return False


def is_collection_in_scene(coll: Any, scene: Any) -> bool:
    """Whether a collection is still part of the scene's hierarchy."""
    try:
        if scene.collection is coll:
            return True
        return any(child is coll for child in scene.collection.children_recursive)
    except Exception:
        return False


def _collect_collider_meshes(obj: Any, scene: Any, out: List[Any]) -> None:
    """Append an entry target if it can contribute collision geometry."""
    if not is_object_valid(obj) or not is_object_in_scene(obj, scene):
        return

    obj_type = safe_object_access(obj, "type")
    if obj_type == "MESH" or is_collection_instance(obj):
        out.append(obj)


def resolve_collider_objects(scene: Any = None, exclude: Optional[List[Any]] = None) -> List[Any]:
    """Resolve the collider list into the objects a collider should be built from.

    Object rows contribute the object itself, collection rows contribute everything
    inside them (``all_objects`` covers nested child collections). Deleted targets
    are skipped, duplicates are collapsed, and anything in ``exclude`` is dropped so
    an object can never be both a falling object and a collider.
    """
    try:
        if scene is None:
            scene = safe_context_access("scene")
        if not scene:
            return []

        entries = getattr(scene, 'pd_colliders', None)
        if not entries:
            return []

        excluded_ids = {id(obj) for obj in (exclude or [])}
        resolved: List[Any] = []
        seen = set()

        for entry in entries:
            candidates: List[Any] = []

            entry_obj = getattr(entry, 'obj', None)
            if entry_obj:
                _collect_collider_meshes(entry_obj, scene, candidates)

            entry_coll = getattr(entry, 'coll', None)
            if entry_coll and is_collection_in_scene(entry_coll, scene):
                try:
                    for member in entry_coll.all_objects:
                        _collect_collider_meshes(member, scene, candidates)
                except Exception as e:
                    logger.warning("Failed to read collider collection contents", e)

            for obj in candidates:
                key = id(obj)
                if key in seen or key in excluded_ids:
                    continue
                seen.add(key)
                resolved.append(obj)

        return resolved

    except Exception as e:
        logger.error("Error resolving collider list", e)
        return []


def is_collider_entry_stale(entry: Any, scene: Any) -> bool:
    """Whether a collider row points at nothing usable any more."""
    entry_obj = getattr(entry, 'obj', None)
    if entry_obj:
        return not is_object_in_scene(entry_obj, scene)

    entry_coll = getattr(entry, 'coll', None)
    if entry_coll:
        return not is_collection_in_scene(entry_coll, scene)

    # Both slots empty: the datablock was freed outright
    return True


def purge_collider_entries(scene: Any = None) -> int:
    """Drop collider rows whose target was deleted. Returns the number removed."""
    try:
        if scene is None:
            scene = safe_context_access("scene")
        if not scene:
            return 0

        entries = getattr(scene, 'pd_colliders', None)
        if entries is None:
            return 0

        stale = [i for i, entry in enumerate(entries)
                 if is_collider_entry_stale(entry, scene)]

        for index in reversed(stale):
            entries.remove(index)

        if stale:
            index_max = max(0, len(entries) - 1)
            if getattr(scene, 'pd_colliders_index', 0) > index_max:
                scene.pd_colliders_index = index_max
            # logger.debug(f"Purged {len(stale)} stale collider entries")

        return len(stale)

    except Exception as e:
        logger.warning("Failed to purge collider entries", e)
        return 0


def count_passive_rigidbodies() -> int:
    """Count passive rigid bodies that will actually take part in the simulation.

    Only objects inside the rigid body world collection are simulated, so that is
    the collection that gets counted.
    """
    try:
        collection = safe_context_access("scene.rigidbody_world.collection")
        if not collection:
            return 0

        count = 0
        for obj in collection.objects:
            if not is_object_valid(obj):
                continue
            rigid_body = safe_object_access(obj, "rigid_body")
            if rigid_body and safe_object_access(rigid_body, "type") == 'PASSIVE':
                count += 1

        return count

    except Exception as e:
        logger.warning("Failed to count passive rigid bodies", e)
        return 0


def count_collision_objects() -> int:
    """Count objects in the scene carrying a Collision modifier (cloth colliders)."""
    try:
        objects = safe_context_access("scene.objects")
        if not objects:
            return 0

        count = 0
        for obj in objects:
            if not is_object_valid(obj):
                continue
            modifiers = safe_object_access(obj, "modifiers")
            if modifiers and any(mod.type == 'COLLISION' for mod in modifiers):
                count += 1

        return count

    except Exception as e:
        logger.warning("Failed to count collision objects", e)
        return 0


def cleanup_invalid_references() -> None:
    """Clean up invalid object references from state."""
    try:
        with SafeOperation("cleanup_invalid_references"):
            # Clean physics_dropper state
            force_obj = state.get_physics_dropper("force_object")
            if force_obj and not is_object_valid(force_obj):
                state.set_physics_dropper("force_object", None)
                # logger.debug("Cleaned invalid force object reference")

            # Clean rigidbody state
            passive = state.get_rigidbody("passive")
            if passive and not is_object_valid(passive):
                state.set_rigidbody("passive", None)
                # logger.debug("Cleaned invalid passive object reference")

            # Clean active object lists
            active_objects = state.get_rigidbody("active")
            if active_objects:
                valid_active = [obj for obj in active_objects if is_object_valid(obj)]
                if len(valid_active) != len(active_objects):
                    state.set_rigidbody("active", valid_active)
                    # logger.debug(f"Cleaned {len(active_objects) - len(valid_active)} invalid active object references")

            # Clean cloth state
            cloth_passive = state.get_cloth("passive")
            if cloth_passive and not is_object_valid(cloth_passive):
                state.set_cloth("passive", None)
                # logger.debug("Cleaned invalid cloth passive object reference")

            cloth_active = state.get_cloth("active")
            if cloth_active:
                valid_cloth_active = [obj for obj in cloth_active if is_object_valid(obj)]
                if len(valid_cloth_active) != len(cloth_active):
                    state.set_cloth("active", valid_cloth_active)
                    # logger.debug(f"Cleaned {len(cloth_active) - len(valid_cloth_active)} invalid cloth active object references")

            # Drop collider rows whose target was deleted (draw() cannot write data,
            # so the UIList shows them as errors until this runs)
            purge_collider_entries()

    except Exception as e:
        logger.error("Error during cleanup of invalid references", e)


def get_performance_info() -> Dict[str, Any]:
    """Get current performance-related information."""
    try:
        scene = safe_context_access("scene")
        if not scene:
            return {}

        object_count = len(scene.objects)
        selected_count = len(safe_context_access("selected_objects", []))

        return {
            "total_objects": object_count,
            "selected_objects": selected_count,
            "large_scene": object_count > constants.LARGE_SCENE_THRESHOLD,
            "performance_warning": object_count > constants.LARGE_SCENE_THRESHOLD,
        }

    except Exception as e:
        logger.error("Error getting performance info", e)
        return {}