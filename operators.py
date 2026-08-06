"""
Operator classes for the Physics Dropper addon.
"""

import bpy
import os
import time
from typing import Set, Optional
from . import constants
from . import utils
from .logger import logger, SafeOperation, log_errors, log_performance, safe_context_access, safe_object_access
from . import rigidbody as rb
from . import cloth as cloth_module
from . import earthquake as eq

###############################################################################
# Mode Selection Operators
###############################################################################

class PD_OT_SetRigid(bpy.types.Operator):
    """Set mode to Rigidbody Physics"""
    bl_idname = "pd.set_rigid"
    bl_label = "Rigidbody"
    bl_description = "Use Rigidbody Physics"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        with SafeOperation("set_rigid_mode"):
            scene = safe_context_access("scene")
            if scene:
                scene.is_rigid = True
                # logger.info("Switched to rigidbody physics mode")
                return {"FINISHED"}
            else:
                self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                return {"CANCELLED"}


class PD_OT_SetCloth(bpy.types.Operator):
    """Set mode to Cloth Physics"""
    bl_idname = "pd.set_cloth"
    bl_label = "Cloth"
    bl_description = "Use Cloth Physics"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        with SafeOperation("set_cloth_mode"):
            scene = safe_context_access("scene")
            if scene:
                scene.is_rigid = False
                # logger.info("Switched to cloth physics mode")
                return {"FINISHED"}
            else:
                self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                return {"CANCELLED"}


###############################################################################
# Main Physics Operators
###############################################################################

class PD_OT_Drop(bpy.types.Operator):
    """Drop objects with physics"""
    bl_idname = "pd.drop"
    bl_label = "Drop"
    bl_description = "Drop all selected objects with physics"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly instead of safe_context_access() for better performance
        return len(context.selected_objects) > 0

    def execute(self, context):
        try:
            with SafeOperation("drop_physics") as op:
                scene = safe_context_access("scene")
                if not scene:
                    self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                    return {"CANCELLED"}

                # Check if already dropped
                if scene.dropped:
                    logger.warning("Physics simulation already active")
                    return {"FINISHED"}

                # Validate scene state
                if not utils.validate_scene_state():
                    self.report({'ERROR'}, "Scene is not in a valid state for physics")
                    return {"CANCELLED"}

                # Check if mesh objects are selected
                if not utils.check_mesh_selected():
                    self.report({'ERROR'}, constants.ERROR_MESSAGES['NO_MESH_SELECTED'])
                    return {"CANCELLED"}

                # Clean up any invalid references
                utils.cleanup_invalid_references()

                # Reset earthquake settings
                eq.reset_fmodifier_list()

                # Clear any existing bake safely
                try:
                    if not utils.safe_mode_set('OBJECT'):
                        logger.warning("Failed to set object mode")

                    rigidbody_world = safe_context_access("scene.rigidbody_world")
                    if rigidbody_world:
                        bpy.ops.ptcache.free_bake_all()
                        # logger.debug("Cleared existing physics cache")
                except Exception as e:
                    logger.warning("Error clearing physics cache", e)
                    # Continue anyway

                # Warn when no collider will be generated and the scene has nothing to collide with
                collider_warning = None
                collider_source = getattr(scene, 'p_collider_source', 'AUTO')
                rigid_mode = safe_context_access("scene.is_rigid", True)

                # Objects being dropped cannot also serve as their own colliders
                if collider_source == 'LIST' and not utils.resolve_collider_objects(
                        scene, exclude=list(context.selected_objects)):
                    collider_warning = ("Collider list is empty - no collision object was created. "
                                        "Add objects to the list or switch Colliders to Auto")
                elif collider_source == 'NONE':
                    if rigid_mode:
                        if utils.count_passive_rigidbodies() == 0:
                            collider_warning = ("Colliders set to None and no passive rigid bodies "
                                                "were found - objects will fall indefinitely")
                    elif utils.count_collision_objects() == 0:
                        collider_warning = ("Colliders set to None and no collision objects "
                                            "were found - cloth will fall through")

                # Start appropriate physics simulation
                is_rigid = safe_context_access("scene.is_rigid", True)
                if is_rigid:
                    if rb.drop_rigid():
                        # logger.info("Started rigidbody physics simulation")
                        pass
                    else:
                        self.report({'ERROR'}, "Failed to start rigidbody simulation")
                        return {"CANCELLED"}
                else:
                    if cloth_module.drop_cloth():
                        # logger.info("Started cloth physics simulation")
                        pass
                    else:
                        self.report({'ERROR'}, "Failed to start cloth simulation")
                        return {"CANCELLED"}

                # Update earthquake if enabled
                eq.update_earthquake()

                # Mark operation as successful
                op.success = True
                if collider_warning:
                    self.report({'WARNING'}, collider_warning)
                else:
                    self.report({'INFO'}, "Physics simulation started successfully")
                return {"FINISHED"}

        except Exception as e:
            logger.error("Unexpected error in drop operation", e)
            self.report({'ERROR'}, f"Physics drop failed: {str(e)}")
            return {"CANCELLED"}


class PD_OT_Apply(bpy.types.Operator):
    """Apply physics simulation"""
    bl_idname = "pd.apply"
    bl_label = "Apply"
    bl_description = "Apply the current state of the dropped objects"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        return context.scene and getattr(context.scene, 'dropped', False)

    def execute(self, context):
        try:
            with SafeOperation("apply_physics") as op:
                scene = safe_context_access("scene")
                if not scene:
                    self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                    return {"CANCELLED"}

                is_rigid = safe_context_access("scene.is_rigid", True)

                if is_rigid:
                    if rb.apply_rigid():
                        # logger.info("Applied rigidbody physics simulation")
                        pass
                    else:
                        self.report({'ERROR'}, "Failed to apply rigidbody simulation")
                        return {"CANCELLED"}
                else:
                    if cloth_module.apply_cloth():
                        # logger.info("Applied cloth physics simulation")
                        pass
                    else:
                        self.report({'ERROR'}, "Failed to apply cloth simulation")
                        return {"CANCELLED"}

                # Stop animation if playing and reset frame
                screen = safe_context_access("screen")
                if screen and getattr(screen, 'is_animation_playing', False):
                    bpy.ops.screen.animation_play()
                    # logger.debug("Stopped animation playback after apply")

                # Set frame to start
                scene = safe_context_access("scene")
                if scene:
                    scene.frame_current = constants.DEFAULT_FRAME_START
                    # logger.debug("Reset frame to start position after apply")

                # Mark operation as successful
                op.success = True
                self.report({'INFO'}, constants.SUCCESS_MESSAGES['PHYSICS_APPLIED'])
                return {"FINISHED"}

        except Exception as e:
            logger.error("Unexpected error in apply operation", e)
            self.report({'ERROR'}, f"Physics application failed: {str(e)}")
            return {"CANCELLED"}


class PD_OT_Reset(bpy.types.Operator):
    """Reset physics simulation"""
    bl_idname = "pd.reset"
    bl_label = "Reset"
    bl_description = "Reset the physics simulation"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        return context.scene and getattr(context.scene, 'dropped', False)

    def execute(self, context):
        try:
            with SafeOperation("reset_physics") as op:
                # Stop animation if playing
                screen = safe_context_access("screen")
                if screen and getattr(screen, 'is_animation_playing', False):
                    bpy.ops.screen.animation_play()
                    # logger.debug("Stopped animation playback")

                # Set frame to start
                scene = safe_context_access("scene")
                if scene:
                    scene.frame_current = constants.DEFAULT_FRAME_START

                # Apply current physics to clear everything
                is_rigid = safe_context_access("scene.is_rigid", True)
                if is_rigid:
                    if not rb.apply_rigid():
                        logger.warning("Issues occurred while resetting rigidbody physics")
                else:
                    if not cloth_module.apply_cloth():
                        logger.warning("Issues occurred while resetting cloth physics")

                # Mark operation as successful
                op.success = True
                # logger.info("Physics reset completed successfully")
                self.report({'INFO'}, constants.SUCCESS_MESSAGES['SIMULATION_RESET'])
                return {"FINISHED"}

        except Exception as e:
            logger.error("Unexpected error in reset operation", e)
            self.report({'ERROR'}, f"Physics reset failed: {str(e)}")
            return {"CANCELLED"}


class PD_OT_ExitPhysicsMode(bpy.types.Operator):
    """Exit physics dropper mode but keep simulation running"""
    bl_idname = "pd.exit_physics_mode"
    bl_label = "Exit Physics Mode"
    bl_description = "Exit physics dropper mode but keep the simulation running"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        return context.scene and getattr(context.scene, 'dropped', False)

    def execute(self, context):
        try:
            with SafeOperation("exit_physics_mode") as op:
                scene = safe_context_access("scene")
                if not scene:
                    self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                    return {"CANCELLED"}

                # Simply mark as not dropped, keeping all physics active
                scene.dropped = False

                # Mark operation as successful
                op.success = True
                # logger.info("Exited physics dropper mode, simulation continues")
                self.report({'INFO'}, "Exited physics mode, simulation continues")
                return {"FINISHED"}

        except Exception as e:
            logger.error("Unexpected error in exit physics mode operation", e)
            self.report({'ERROR'}, f"Exit physics mode failed: {str(e)}")
            return {"CANCELLED"}


###############################################################################
# Collider List Operators
###############################################################################

class PD_OT_ColliderAddSelected(bpy.types.Operator):
    """Add the selected objects to the collider list"""
    bl_idname = "pd.collider_add_selected"
    bl_label = "Add Selected"
    bl_description = "Add the selected objects to the collider list"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    def execute(self, context):
        try:
            scene = safe_context_access("scene")
            if not scene:
                self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                return {"CANCELLED"}

            existing = {entry.obj.name for entry in scene.pd_colliders if entry.obj}

            added = 0
            skipped = 0
            for obj in context.selected_objects:
                if not utils.is_object_valid(obj):
                    continue

                if obj.type != "MESH" and not utils.is_collection_instance(obj):
                    skipped += 1
                    continue

                if obj.name in existing:
                    continue

                entry = scene.pd_colliders.add()
                entry.obj = obj
                existing.add(obj.name)
                added += 1

            if added:
                scene.pd_colliders_index = len(scene.pd_colliders) - 1

            if not added and not skipped:
                self.report({'INFO'}, "Already in the collider list")
            elif skipped:
                self.report({'INFO'}, f"Added {added}, skipped {skipped} non-mesh object(s)")
            else:
                self.report({'INFO'}, f"Added {added} collider(s)")

            return {"FINISHED"}

        except Exception as e:
            logger.error("Failed to add selected objects to collider list", e)
            self.report({'ERROR'}, f"Could not add colliders: {str(e)}")
            return {"CANCELLED"}


class PD_OT_ColliderAddCollection(bpy.types.Operator):
    """Add the active collection to the collider list"""
    bl_idname = "pd.collider_add_collection"
    bl_label = "Add Collection"
    bl_description = ("Add the active collection to the collider list. Its contents are "
                      "resolved on Drop, so objects added to it later are picked up too")
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.collection is not None

    def execute(self, context):
        try:
            scene = safe_context_access("scene")
            if not scene:
                self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                return {"CANCELLED"}

            collection = context.collection
            if not collection:
                self.report({'WARNING'}, "No active collection")
                return {"CANCELLED"}

            for entry in scene.pd_colliders:
                if entry.coll and entry.coll.name == collection.name:
                    self.report({'INFO'}, f"'{collection.name}' is already in the list")
                    return {"FINISHED"}

            entry = scene.pd_colliders.add()
            entry.coll = collection
            scene.pd_colliders_index = len(scene.pd_colliders) - 1

            mesh_count = sum(1 for obj in collection.all_objects if obj.type == "MESH")
            self.report({'INFO'}, f"Added '{collection.name}' ({mesh_count} mesh objects)")
            return {"FINISHED"}

        except Exception as e:
            logger.error("Failed to add collection to collider list", e)
            self.report({'ERROR'}, f"Could not add collection: {str(e)}")
            return {"CANCELLED"}


class PD_OT_ColliderRemove(bpy.types.Operator):
    """Remove the highlighted entry from the collider list"""
    bl_idname = "pd.collider_remove"
    bl_label = "Remove Collider"
    bl_description = "Remove the highlighted entry from the collider list"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene and len(context.scene.pd_colliders) > 0

    def execute(self, context):
        try:
            scene = context.scene
            index = scene.pd_colliders_index

            if index < 0 or index >= len(scene.pd_colliders):
                self.report({'WARNING'}, "No collider selected")
                return {"CANCELLED"}

            scene.pd_colliders.remove(index)
            scene.pd_colliders_index = min(index, max(0, len(scene.pd_colliders) - 1))
            return {"FINISHED"}

        except Exception as e:
            logger.error("Failed to remove collider entry", e)
            self.report({'ERROR'}, f"Could not remove collider: {str(e)}")
            return {"CANCELLED"}


class PD_OT_ColliderClear(bpy.types.Operator):
    """Empty the collider list"""
    bl_idname = "pd.collider_clear"
    bl_label = "Clear Collider List"
    bl_description = "Remove every entry from the collider list"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene and len(context.scene.pd_colliders) > 0

    def execute(self, context):
        try:
            scene = context.scene
            removed = len(scene.pd_colliders)
            scene.pd_colliders.clear()
            scene.pd_colliders_index = 0
            self.report({'INFO'}, f"Cleared {removed} collider entr{'y' if removed == 1 else 'ies'}")
            return {"FINISHED"}

        except Exception as e:
            logger.error("Failed to clear collider list", e)
            self.report({'ERROR'}, f"Could not clear collider list: {str(e)}")
            return {"CANCELLED"}


class PD_OT_ColliderSelect(bpy.types.Operator):
    """Select the objects the collider list resolves to"""
    bl_idname = "pd.collider_select"
    bl_label = "Select Colliders"
    bl_description = "Select every object the collider list resolves to, to check what it covers"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene and len(context.scene.pd_colliders) > 0

    def execute(self, context):
        try:
            objects = utils.resolve_collider_objects(context.scene)
            if not objects:
                self.report({'WARNING'}, "Collider list resolves to nothing")
                return {"CANCELLED"}

            utils.safe_deselect_all()

            selected = 0
            unselectable = 0
            for obj in objects:
                if utils.safe_select_object(obj):
                    selected += 1
                else:
                    # Hidden or in an excluded collection. Still becomes a collider
                    # on Drop, it just cannot be selected here.
                    unselectable += 1

            if unselectable:
                self.report({'INFO'}, f"Selected {selected}, {unselectable} hidden (still used as colliders)")
            else:
                self.report({'INFO'}, f"Selected {selected} collider object(s)")

            return {"FINISHED"}

        except Exception as e:
            logger.error("Failed to select collider objects", e)
            self.report({'ERROR'}, f"Could not select colliders: {str(e)}")
            return {"CANCELLED"}


###############################################################################
# Force Field Operators
###############################################################################

class PD_OT_SimpleForce(bpy.types.Operator):
    """Add a simple force field"""
    bl_idname = "pd.simple_force"
    bl_label = "Add Simple Force"
    bl_description = "Add a simple force field"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        return context.scene and getattr(context.scene, 'dropped', False)

    def execute(self, context):
        try:
            with SafeOperation("add_simple_force"):
                # Get location from active object or use default
                active_object = safe_context_access("active_object")
                if active_object:
                    location = safe_object_access(active_object, "location", (0, 0, 0))
                else:
                    location = (0, 0, 0)
                    logger.warning("No active object found, using default location for force field")

                # Add force field
                bpy.ops.object.effector_add(
                    type='FORCE',
                    radius=1.0,
                    enter_editmode=False,
                    align='WORLD',
                    location=location
                )

                # Get the newly created force object
                force_object = safe_context_access("active_object")
                if not force_object:
                    self.report({'ERROR'}, "Failed to create force field object")
                    return {"CANCELLED"}

                # Configure force field
                utils.state.set_physics_dropper("force_object", force_object)

                # Set display properties
                force_object.empty_display_type = 'SPHERE'

                scene = safe_context_access("scene")
                if scene:
                    force_object.empty_display_size = getattr(scene, 'forcedistance', constants.FORCE_DISTANCE_DEFAULT)

                    # Set force field properties safely
                    if hasattr(force_object, 'field'):
                        force_object.field.strength = getattr(scene, 'forcestrength', constants.FORCE_STRENGTH_DEFAULT)
                        force_object.field.use_max_distance = True
                        force_object.field.distance_max = getattr(scene, 'forcedistance', constants.FORCE_DISTANCE_DEFAULT)
                        force_object.field.flow = getattr(scene, 'forceflow', constants.FORCE_FLOW_DEFAULT)

                # logger.info("Added force field successfully")
                self.report({'INFO'}, constants.SUCCESS_MESSAGES['FORCE_ADDED'])
                return {"FINISHED"}

        except Exception as e:
            logger.error("Error adding force field", e)
            self.report({'ERROR'}, f"Failed to add force field: {str(e)}")
            return {"CANCELLED"}


class PD_OT_SimpleForceRemove(bpy.types.Operator):
    """Remove the simple force field"""
    bl_idname = "pd.simple_force_remove"
    bl_label = "Remove Simple Force"
    bl_description = "Remove the simple force field"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        force_obj = utils.state.get_physics_dropper("force_object")
        return force_obj is not None and utils.is_object_valid(force_obj)

    def execute(self, context):
        if rb.remove_simple_force():
            self.report({'INFO'}, constants.SUCCESS_MESSAGES['FORCE_REMOVED'])
            return {"FINISHED"}
        else:
            self.report({'WARNING'}, "Force field was already removed or not found")
            return {"FINISHED"}  # Still consider it successful


class PD_OT_ForceMode(bpy.types.Operator):
    """Modal force field operator - move force with mouse"""
    bl_idname = "pd.force_mode"
    bl_label = "Force Mode"
    bl_description = "Interactive force field mode - move with mouse, scroll to adjust distance"
    bl_options = {"REGISTER", "UNDO", "BLOCKING"}

    force_object = None
    initial_mouse_x = 0
    initial_mouse_y = 0
    initial_distance = 1.0
    initial_force_location = None
    view_distance = 5.0

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        return context.scene and getattr(context.scene, 'dropped', False)

    def invoke(self, context, event):
        """Start force mode"""
        try:
            # Store initial mouse position
            self.initial_mouse_x = event.mouse_x
            self.initial_mouse_y = event.mouse_y

            # Create force field at cursor location using raycast
            scene = safe_context_access("scene")
            if not scene:
                self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                return {"CANCELLED"}

            # Get 3D location from mouse position
            region = safe_context_access("region")
            region_3d = safe_context_access("region_data")

            if not (region and region_3d):
                self.report({'ERROR'}, "Cannot access 3D viewport region")
                return {"CANCELLED"}

            # Convert mouse coordinates to 3D space and perform raycast for initial placement only
            from bpy_extras import view3d_utils
            from mathutils import Vector

            coord = (event.mouse_region_x, event.mouse_region_y)

            # Get view direction and origin
            view_vector = view3d_utils.region_2d_to_vector_3d(region, region_3d, coord)
            ray_origin = view3d_utils.region_2d_to_origin_3d(region, region_3d, coord)

            # Perform raycast to find surface hit for initial placement
            depsgraph = safe_context_access("evaluated_depsgraph_get")()
            if depsgraph:
                # Cast ray and get hit location
                hit, location, normal, index, obj, matrix = scene.ray_cast(
                    depsgraph, ray_origin, view_vector
                )

                if not hit:
                    # No hit - place at default distance from camera
                    location = ray_origin + view_vector * 5.0
                    self.view_distance = 5.0
                else:
                    # Offset slightly from surface along normal to avoid z-fighting
                    location = location + normal * 0.1
                    # Calculate distance from camera for grab-like behavior
                    self.view_distance = (location - ray_origin).length
            else:
                # Fallback if no depsgraph available
                location = ray_origin + view_vector * 5.0
                self.view_distance = 5.0

            # Store initial force location for grab-like movement
            self.initial_force_location = location.copy()

            # Add force field
            bpy.ops.object.effector_add(
                type='FORCE',
                radius=1.0,
                enter_editmode=False,
                align='WORLD',
                location=location
            )

            # Get the newly created force object
            self.force_object = safe_context_access("active_object")
            if not self.force_object:
                self.report({'ERROR'}, "Failed to create force field object")
                return {"CANCELLED"}

            # Configure force field
            utils.state.set_physics_dropper("force_object", self.force_object)

            # Set display properties
            self.force_object.empty_display_type = 'SPHERE'
            self.initial_distance = getattr(scene, 'forcedistance', constants.FORCE_DISTANCE_DEFAULT)
            self.force_object.empty_display_size = self.initial_distance

            # Set force field properties safely
            if hasattr(self.force_object, 'field'):
                self.force_object.field.strength = getattr(scene, 'forcestrength', constants.FORCE_STRENGTH_DEFAULT)
                self.force_object.field.use_max_distance = True
                self.force_object.field.distance_max = self.initial_distance
                self.force_object.field.flow = getattr(scene, 'forceflow', constants.FORCE_FLOW_DEFAULT)

            # Add modal handler
            context.window_manager.modal_handler_add(self)

            # Set cursor to indicate mode
            context.window.cursor_modal_set('EYEDROPPER')

            return {"RUNNING_MODAL"}

        except Exception as e:
            logger.error("Error starting force mode", e)
            self.report({'ERROR'}, f"Failed to start force mode: {str(e)}")
            return {"CANCELLED"}

    def modal(self, context, event):
        """Handle modal events"""
        try:
            # Check if force object still exists
            if not self.force_object or not utils.is_object_valid(self.force_object):
                context.window.cursor_modal_restore()
                return {"CANCELLED"}

            if event.type == 'MOUSEMOVE':
                # Update force object location like a grabbed object (maintain distance from camera)
                region = safe_context_access("region")
                region_3d = safe_context_access("region_data")

                if region and region_3d:
                    from bpy_extras import view3d_utils

                    coord = (event.mouse_region_x, event.mouse_region_y)

                    # Get view direction and origin
                    view_vector = view3d_utils.region_2d_to_vector_3d(region, region_3d, coord)
                    ray_origin = view3d_utils.region_2d_to_origin_3d(region, region_3d, coord)

                    # Check if Ctrl is held for surface snapping
                    if event.ctrl:
                        # Perform raycast to snap to surface
                        scene = safe_context_access("scene")
                        if scene:
                            depsgraph = safe_context_access("evaluated_depsgraph_get")()
                            if depsgraph:
                                # Cast ray and get hit location
                                hit, location, normal, index, obj, matrix = scene.ray_cast(
                                    depsgraph, ray_origin, view_vector
                                )

                                if hit:
                                    # Snap to surface with slight offset along normal
                                    new_location = location + normal * 0.1
                                    # Update view distance for consistent behavior
                                    self.view_distance = (new_location - ray_origin).length
                                else:
                                    # No hit - use default distance behavior
                                    new_location = ray_origin + view_vector * self.view_distance
                            else:
                                # Fallback if no depsgraph available
                                new_location = ray_origin + view_vector * self.view_distance
                        else:
                            # Fallback if no scene available
                            new_location = ray_origin + view_vector * self.view_distance
                    else:
                        # Normal behavior - move force object like a grabbed object at fixed distance from camera
                        new_location = ray_origin + view_vector * self.view_distance

                    self.force_object.location = new_location

            elif event.type == 'WHEELUPMOUSE':
                # Increase force distance
                scene = safe_context_access("scene")
                if scene:
                    current_distance = getattr(scene, 'forcedistance', constants.FORCE_DISTANCE_DEFAULT)
                    new_distance = min(current_distance * 1.1, constants.FORCE_DISTANCE_MAX)
                    scene.forcedistance = new_distance

                    # Update force object properties
                    self.force_object.empty_display_size = new_distance
                    if hasattr(self.force_object, 'field'):
                        self.force_object.field.distance_max = new_distance

            elif event.type == 'WHEELDOWNMOUSE':
                # Decrease force distance
                scene = safe_context_access("scene")
                if scene:
                    current_distance = getattr(scene, 'forcedistance', constants.FORCE_DISTANCE_DEFAULT)
                    new_distance = max(current_distance * 0.9, constants.FORCE_DISTANCE_MIN)
                    scene.forcedistance = new_distance

                    # Update force object properties
                    self.force_object.empty_display_size = new_distance
                    if hasattr(self.force_object, 'field'):
                        self.force_object.field.distance_max = new_distance

            elif event.type in {'F', 'RIGHTMOUSE', 'ESC'}:
                # Exit force mode and remove force field
                if event.value == 'PRESS':
                    context.window.cursor_modal_restore()
                    if self.force_object and utils.is_object_valid(self.force_object):
                        utils.safe_object_delete(self.force_object)
                        utils.state.set_physics_dropper("force_object", None)
                    return {"FINISHED"}

            return {"RUNNING_MODAL"}

        except Exception as e:
            logger.error("Error in force mode modal", e)
            context.window.cursor_modal_restore()
            return {"CANCELLED"}

    def execute(self, context):
        """Direct execution (fallback)"""
        return self.invoke(context, None)


###############################################################################
# Baking Operators
###############################################################################



class PD_OT_BakeSimKeyframes(bpy.types.Operator):
    """Bake physics to keyframes"""
    bl_idname = "pd.bake_sim_keyframes"
    bl_label = "Bake to Keyframes"
    bl_description = "Bake current simulation to keyframes (preserves earthquake effects and external influences)"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        scene = context.scene
        screen = context.screen

        # Only allow baking when simulation is dropped AND animation is paused AND rigidbody
        simulation_active = scene and getattr(scene, 'dropped', False) and getattr(scene, 'is_rigid', True)
        animation_paused = not (screen and getattr(screen, 'is_animation_playing', False))

        return simulation_active and animation_paused

    def execute(self, context):
        try:
            with SafeOperation("bake_simulation_keyframes") as op:
                from . import bake_utils

                scene = safe_context_access("scene")
                if not scene:
                    self.report({'ERROR'}, constants.ERROR_MESSAGES['INVALID_CONTEXT'])
                    return {"CANCELLED"}

                start_frame = getattr(scene, 'w_startframe', constants.DEFAULT_FRAME_START)
                current_frame = scene.frame_current

                # Use current frame as end frame for baking
                end_frame = current_frame

                # Check if animation is currently playing
                screen = safe_context_access("screen")
                if screen and getattr(screen, 'is_animation_playing', False):
                    self.report({'ERROR'}, "Cannot bake while animation is playing. Please pause the timeline first.")
                    return {"CANCELLED"}

                # Validate frame range
                if end_frame < start_frame:
                    self.report({'ERROR'}, f"Current frame ({current_frame}) is before start frame ({start_frame}). Please advance the timeline.")
                    return {"CANCELLED"}

                # logger.info(f"Baking simulation to keyframes from frame {start_frame} to {end_frame} (current frame)")

                # Step 1: First bake to cache (this preserves the current simulation state)
                try:
                    from . import bake_utils
                    bake_utils.rb_bake_from_current_cache()
                    # logger.info("Successfully baked current simulation to cache")
                except Exception as e:
                    logger.error("Failed to bake to cache before keyframe baking", e)
                    self.report({'ERROR'}, "Failed to bake current simulation to cache")
                    return {"CANCELLED"}

                # Step 2: Select active objects for keyframe baking
                if not rb.select_active():
                    self.report({'ERROR'}, "No active rigidbody objects found")
                    return {"CANCELLED"}

                # Step 3: Bake to keyframes from the cached simulation
                try:
                    bpy.ops.rigidbody.bake_to_keyframes(
                        frame_start=start_frame,
                        frame_end=end_frame,
                        step=1
                    )
                    # logger.info("Successfully baked cached simulation to keyframes")

                    # Step 4: Reset to start state like apply/reset does
                    # Stop animation if playing
                    screen = safe_context_access("screen")
                    if screen and getattr(screen, 'is_animation_playing', False):
                        bpy.ops.screen.animation_play()
                        # logger.debug("Stopped animation playback after keyframe baking")

                    # Set frame to start
                    scene.frame_current = constants.DEFAULT_FRAME_START
                    # logger.debug("Reset frame to start position after keyframe baking")

                    # Clear the baked cache since we've baked to keyframes
                    try:
                        from . import bake_utils
                        bake_utils.clear_rigidbody_bake()
                        # logger.info("Cleared baked cache after keyframe baking")
                    except Exception as e:
                        logger.warning("Failed to clear baked cache after keyframe baking", e)

                    # Apply the simulation (this cleans up physics and finalizes transforms)
                    if rb.apply_rigid():
                        # logger.info("Applied rigidbody simulation after keyframe baking")
                        pass
                    else:
                        logger.warning("Issues occurred while applying rigidbody after keyframe baking")

                    # Mark operation as successful
                    op.success = True
                    self.report({'INFO'}, constants.SUCCESS_MESSAGES['BAKING_COMPLETE'])
                    return {"FINISHED"}

                except Exception as e:
                    logger.error("Error baking to keyframes", e)
                    self.report({'ERROR'}, f"Failed to bake to keyframes: {str(e)}")
                    return {"CANCELLED"}

        except Exception as e:
            logger.error("Unexpected error in keyframe baking operation", e)
            self.report({'ERROR'}, f"Keyframe baking failed: {str(e)}")
            return {"CANCELLED"}

    def _cleanup_after_keyframe_bake(self):
        """Clean up after keyframe baking."""
        try:
            # Clean up COLLIDER object
            utils.safe_deselect_all()

            scene = safe_context_access("scene")
            if scene:
                collider = scene.objects.get(constants.COLLIDER_OBJECT_NAME)
                if collider and utils.is_object_valid(collider):
                    utils.safe_object_delete(collider)
                    # logger.debug("COLLIDER object deleted after keyframe bake")

                # Also clean up passive object
                passive_obj = utils.state.get_rigidbody("passive")
                if passive_obj and utils.is_object_valid(passive_obj):
                    utils.safe_object_delete(passive_obj)
                    utils.state.set_rigidbody("passive", None)
                    # logger.debug("Passive object deleted after keyframe bake")

        except Exception as e:
            logger.warning("Error during keyframe bake cleanup", e)


###############################################################################
# Animation Control Operators
###############################################################################

class PD_OT_PauseSim(bpy.types.Operator):
    """Toggle animation playback"""
    bl_idname = "pd.pause_sim"
    bl_label = "Pause/Play Simulation"
    bl_description = "Pause or play the physics simulation"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        # Use context directly for better performance in poll methods
        return context.scene and getattr(context.scene, 'dropped', False)

    def execute(self, context):
        try:
            screen = safe_context_access("screen")
            if screen:
                was_playing = getattr(screen, 'is_animation_playing', False)
                bpy.ops.screen.animation_play()

                if was_playing:
                    # logger.debug("Paused animation playback")
                    pass
                else:
                    # logger.debug("Started animation playback")
                    pass

                return {"FINISHED"}
            else:
                self.report({'ERROR'}, "Cannot access screen context")
                return {"CANCELLED"}

        except Exception as e:
            logger.error("Error toggling animation playback", e)
            self.report({'ERROR'}, f"Failed to toggle playback: {str(e)}")
            return {"CANCELLED"}


###############################################################################
# Misc Operators
###############################################################################

class PD_OT_Donate(bpy.types.Operator):
    """Show donation dialog"""
    bl_idname = "pd.donate"
    bl_label = "Donate"
    bl_description = "Support the development of this addon"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=300)

    def draw(self, context):
        layout = self.layout
        split = layout.split(align=True, factor=0.5)
        split.scale_y = 1.5

        # Get icons safely
        icons = safe_context_access("scene.physics_dropper_icons")

        # Buy me a coffee button
        op = split.operator("wm.url_open", text="Buy me a Tea")
        if icons and 'BMAC' in icons:
            op.icon_value = icons['BMAC'].icon_id
        op.url = "https://buymeacoffee.com/FunAddons"

        # PayPal button
        op = split.operator("wm.url_open", text="Paypal")
        if icons and 'PAYPAL' in icons:
            op.icon_value = icons['PAYPAL'].icon_id
        op.url = "https://www.paypal.com/donate/?hosted_button_id=JYSV3UW4TJR64"

    def execute(self, context):
        return {"FINISHED"}




###############################################################################
# Register/Unregister
###############################################################################

# All operator classes to register
operators = [
    PD_OT_SetRigid,
    PD_OT_SetCloth,
    PD_OT_Drop,
    PD_OT_Apply,
    PD_OT_Reset,
    PD_OT_ExitPhysicsMode,
    PD_OT_ColliderAddSelected,
    PD_OT_ColliderAddCollection,
    PD_OT_ColliderRemove,
    PD_OT_ColliderClear,
    PD_OT_ColliderSelect,
    PD_OT_SimpleForce,
    PD_OT_SimpleForceRemove,
    PD_OT_ForceMode,
    PD_OT_BakeSimKeyframes,
    PD_OT_PauseSim,
    PD_OT_Donate,
]

def get_addon_preferences():
    """Get extension preferences with safe fallback to defaults."""
    try:
        preferences = bpy.context.preferences
        # Try extension format first (Blender 4.5+)
        try:
            addon_prefs = preferences.addons[__package__].preferences
            return addon_prefs
        except (KeyError, AttributeError):
            # Fallback to legacy addon format
            addon_prefs = preferences.addons['physics_dropper'].preferences
            return addon_prefs
    except (KeyError, AttributeError):
        # Return None if preferences not available (fallback to constants)
        return None


# Register keymaps
def register_keymaps() -> bool:
    """Register keyboard shortcuts with improved error handling."""
    try:
        wm = bpy.context.window_manager
        if not wm:
            logger.error("Cannot access window manager for keymap registration")
            return False

        kc = wm.keyconfigs.addon
        if not kc:
            logger.error("Cannot access addon keyconfigs")
            return False

        registered_count = 0

        # Apply shortcut (Shift+V)
        try:
            km = kc.keymaps.new(name="3D View", space_type="VIEW_3D")
            kmi = km.keymap_items.new(
                "pd.apply",
                type=constants.DEFAULT_KEYMAPS['apply']['type'],
                value="PRESS",
                shift=constants.DEFAULT_KEYMAPS['apply']['shift'],
                ctrl=constants.DEFAULT_KEYMAPS['apply']['ctrl'],
                alt=constants.DEFAULT_KEYMAPS['apply']['alt']
            )
            utils.addon_keymaps['apply'] = (km, kmi)
            registered_count += 1
        except Exception as e:
            logger.warning("Failed to register 'apply' keymap", e)

        # Drop shortcut (V)
        try:
            km = kc.keymaps.new(name="3D View", space_type="VIEW_3D")
            kmi = km.keymap_items.new(
                "pd.drop",
                type=constants.DEFAULT_KEYMAPS['drop']['type'],
                value="PRESS",
                shift=constants.DEFAULT_KEYMAPS['drop']['shift'],
                ctrl=constants.DEFAULT_KEYMAPS['drop']['ctrl'],
                alt=constants.DEFAULT_KEYMAPS['drop']['alt']
            )
            utils.addon_keymaps['drop'] = (km, kmi)
            registered_count += 1
        except Exception as e:
            logger.warning("Failed to register 'drop' keymap", e)

        # Force Mode (F)
        try:
            km = kc.keymaps.new(name="3D View", space_type="VIEW_3D")
            kmi = km.keymap_items.new(
                "pd.force_mode",
                type=constants.DEFAULT_KEYMAPS['force']['type'],
                value="PRESS",
                shift=constants.DEFAULT_KEYMAPS['force']['shift'],
                ctrl=constants.DEFAULT_KEYMAPS['force']['ctrl'],
                alt=constants.DEFAULT_KEYMAPS['force']['alt']
            )
            utils.addon_keymaps['force'] = (km, kmi)
            registered_count += 1
        except Exception as e:
            logger.warning("Failed to register 'force' keymap", e)

        # logger.info(f"Registered {registered_count}/3 keymaps successfully")
        return registered_count > 0

    except Exception as e:
        logger.error("Critical error during keymap registration", e)
        return False

def unregister_keymaps() -> bool:
    """Unregister keyboard shortcuts with safe cleanup."""
    try:
        unregistered_count = 0

        for km_name, (km, kmi) in list(utils.addon_keymaps.items()):
            try:
                km.keymap_items.remove(kmi)
                unregistered_count += 1
                # logger.debug(f"Unregistered keymap: {km_name}")
            except Exception as e:
                logger.warning(f"Failed to unregister keymap {km_name}", e)

        utils.addon_keymaps.clear()
        # logger.info(f"Unregistered {unregistered_count} keymaps")
        return True

    except Exception as e:
        logger.error("Error during keymap unregistration", e)
        return False

def register() -> bool:
    """Register operators and keymaps with improved error handling."""
    try:
        registered_operators = 0

        for cls in operators:
            try:
                bpy.utils.register_class(cls)
                registered_operators += 1
                # logger.debug(f"Registered operator: {cls.__name__}")
            except Exception as e:
                logger.error(f"Failed to register operator {cls.__name__}", e)

        if not register_keymaps():
            logger.warning("Keymap registration had issues")

        # logger.info(f"Registered {registered_operators}/{len(operators)} operators")
        return registered_operators > 0

    except Exception as e:
        logger.error("Critical error during operator registration", e)
        return False

def unregister() -> bool:
    """Unregister operators and keymaps with safe cleanup."""
    try:
        if not unregister_keymaps():
            logger.warning("Keymap unregistration had issues")

        unregistered_operators = 0

        for cls in reversed(operators):
            try:
                bpy.utils.unregister_class(cls)
                unregistered_operators += 1
                # logger.debug(f"Unregistered operator: {cls.__name__}")
            except Exception as e:
                logger.warning(f"Failed to unregister operator {cls.__name__}", e)

        # logger.info(f"Unregistered {unregistered_operators}/{len(operators)} operators")
        return True

    except Exception as e:
        logger.error("Error during operator unregistration", e)
        return False