import trimesh
import cv2
import numpy as np
from shapely.geometry import Polygon
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon as MPLPolygon
from matplotlib.widgets import Slider, Button
import argparse

### Variables
PHYSICAL_CYLINDER_RADIUS = 40.0
CYLINDER_HEIGHT = 60.0
WALL_THICKNESS = 1.5
LIGHT_HEIGHT = 100.0
PLATE_HEIGHT = 3.0

CENTER_PILLAR_RADIUS = 5.0
CENTER_PILLAR_HEIGHT = 60.0
CROSS_HEAD_HEIGHT = 15.0
CROSS_ARM_THICKNESS = 2.0

parser = argparse.ArgumentParser(description='ShadowLamp Designer - Create 3D-printable shadow lamps from images')
parser.add_argument(
    '--image', 
    '-i',
    type=str, 
    default='./template/bunny.png',
    help='Path to the input image file (default: ./template/bunny.png)'
)
args = parser.parse_args()
    
def get_smooth_contour():
    img = cv2.imread(args.image, cv2.IMREAD_GRAYSCALE)
    if img is None: 
        raise FileNotFoundError(f"Could not find {args.image}")
    _, binary = cv2.threshold(img, 127, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnt = max(contours, key=cv2.contourArea)
    epsilon = 0.001 * cv2.arcLength(cnt, True)
    approx = cv2.approxPolyDP(cnt, epsilon, True)
    pts = approx.reshape(-1, 2).astype(float)
    center = (np.min(pts, axis=0) + np.max(pts, axis=0)) / 2
    pts -= center
    pts[:, 1] *= -1 
    return pts

def calculate_cylinder_shadow_radius(cylinder_radius, cylinder_top_z, light_z, shadow_z):
    # Ray from light through cylinder edge
    # t parameter where ray hits shadow_z plane
    t = (light_z - shadow_z) / (light_z - cylinder_top_z)
    shadow_radius = cylinder_radius * t
    return shadow_radius

def scale_contour_to_virtual_cylinder(contour, virtual_cylinder_radius):
    # Scale contour to fit nicely inside virtual cylinder
    # Using 3x the virtual cylinder diameter as target width
    target_width = virtual_cylinder_radius * 6.0
    current_width = np.max(contour[:, 0]) - np.min(contour[:, 0])
    scale = target_width / current_width
    return contour * scale

def create_projection_volume(contour_pts, light_source, z_base=-10.0):
    poly = Polygon(contour_pts)
    v2d, faces_base = trimesh.creation.triangulate_polygon(poly)
    v3d_base = np.column_stack([v2d, np.full(len(v2d), z_base)])
    node_map = {tuple(np.round(v[:2], 3)): i for i, v in enumerate(v3d_base)}
    apex_idx = len(v3d_base)
    all_vertices = np.vstack([v3d_base, light_source])
    side_faces = []
    for i in range(len(contour_pts)):
        p1 = tuple(np.round(contour_pts[i], 3))
        p2 = tuple(np.round(contour_pts[(i + 1) % len(contour_pts)], 3))
        idx1, idx2 = node_map.get(p1), node_map.get(p2)
        if idx1 is not None and idx2 is not None:
            side_faces.append([idx1, idx2, apex_idx])
    mesh = trimesh.Trimesh(
        vertices=all_vertices, 
        faces=np.vstack([faces_base, side_faces]), 
        process=True
    )
    mesh.fix_normals()
    return mesh

def create_cross_head(center_x, center_y, z_bottom):
    h_arm = trimesh.creation.box(
        extents=[CENTER_PILLAR_RADIUS * 2, CROSS_ARM_THICKNESS, CROSS_HEAD_HEIGHT]
    )
    h_arm.apply_translation([center_x, center_y, z_bottom + CROSS_HEAD_HEIGHT/2])
    
    v_arm = trimesh.creation.box(
        extents=[CROSS_ARM_THICKNESS, CENTER_PILLAR_RADIUS * 2, CROSS_HEAD_HEIGHT]
    )
    v_arm.apply_translation([center_x, center_y, z_bottom + CROSS_HEAD_HEIGHT/2])
    
    cross = trimesh.util.concatenate([h_arm, v_arm])
    return cross

def generate_stl(cntr, cylinder_offset_x, cylinder_offset_y, output_file="output.stl"):
    print("- Generating STL...")
    print(f"Cylinder offset: ({cylinder_offset_x:.1f}, {cylinder_offset_y:.1f})")
    
    # Create cylinder at the offset position
    outer = trimesh.creation.cylinder(
        radius=PHYSICAL_CYLINDER_RADIUS, 
        height=CYLINDER_HEIGHT, 
        sections=128
    )
    outer.apply_translation([cylinder_offset_x, cylinder_offset_y, CYLINDER_HEIGHT/2])
    
    inner = trimesh.creation.cylinder(
        radius=PHYSICAL_CYLINDER_RADIUS - WALL_THICKNESS, 
        height=CYLINDER_HEIGHT + 2, 
        sections=128
    )
    inner.apply_translation([cylinder_offset_x, cylinder_offset_y, CYLINDER_HEIGHT/2])
    
    hollow_cyl = outer.difference(inner, engine='manifold')
    
    # Create projection volume (shadow stays centered at (0,0,z))
    light_source = np.array([0, 0, LIGHT_HEIGHT])
    cutter = create_projection_volume(cntr, light_source)
    
    # Find the intersection with the cylinder wall
    print("Creating Solid Island...")
    island = hollow_cyl.intersection(cutter, engine='manifold')
    
    # Create Bottom Ring and Base Plate
    print("Creating Bottom Ring and Base Plate...")
    ring_h = 3.0
    bottom_ring = trimesh.creation.cylinder(
        radius=PHYSICAL_CYLINDER_RADIUS, 
        height=ring_h, 
        sections=128
    )
    bottom_ring.apply_translation([cylinder_offset_x, cylinder_offset_y, ring_h/2])
    cage = bottom_ring.difference(inner, engine='manifold')
    
    base_plate = trimesh.creation.cylinder(
        radius=PHYSICAL_CYLINDER_RADIUS, 
        height=PLATE_HEIGHT, 
        sections=128
    )
    base_plate.apply_translation([cylinder_offset_x, cylinder_offset_y, PLATE_HEIGHT/2])
    
    # Create Central Light Support Pillar
    print("Creating Central Light Support Pillar...")
    center_pillar = trimesh.creation.cylinder(
        radius=CENTER_PILLAR_RADIUS,
        height=CENTER_PILLAR_HEIGHT,
        sections=32  # Fewer sections needed for small cylinder
    )
    # Position at cylinder center, starting from z=0
    center_pillar.apply_translation([
        cylinder_offset_x, 
        cylinder_offset_y, 
        CENTER_PILLAR_HEIGHT/2
    ])
    
    # Create Cross-Head Connector
    print("Creating Cross-Head Connector...")
    cross_head = create_cross_head(
        cylinder_offset_x,
        cylinder_offset_y,
        CENTER_PILLAR_HEIGHT
    )
    
    print("Merging all parts...")
    final_mesh = trimesh.util.concatenate([base_plate, cage, island, center_pillar, cross_head])
    
    final_mesh.export(output_file)
    print(f"'{output_file}' generated.")
    return output_file

class InteractiveShadowDesigner:
    def __init__(self):
        self.base_contour = get_smooth_contour()
        
        # UI State
        self.virtual_cylinder_radius = 40.0
        self.cylinder_offset = [0.0, 0.0]
        self.dragging = False
        self.drag_offset = [0, 0]
        
        self.update_shadow()
        self.shadow_z = -10.0
        self.update_shadow_radius()
        self.setup_ui()
        
    def update_shadow(self):
        self.shadow = scale_contour_to_virtual_cylinder(
            self.base_contour, 
            self.virtual_cylinder_radius
        )
        
    def update_shadow_radius(self):
        self.cylinder_shadow_radius = calculate_cylinder_shadow_radius(
            PHYSICAL_CYLINDER_RADIUS,
            CYLINDER_HEIGHT,
            LIGHT_HEIGHT,
            self.shadow_z
        )
        
    def setup_ui(self):
        self.fig, self.ax = plt.subplots(figsize=(10, 10))
        plt.subplots_adjust(left=0.1, bottom=0.2)
        
        # Set up the axes
        self.ax.set_xlim(-150, 150)
        self.ax.set_ylim(-150, 150)
        self.ax.set_aspect('equal')
        self.ax.grid(True, alpha=0.3)
        self.ax.set_title('Shadow Lamp Designer - Top View\n(Drag the cylinder to desired position)', fontsize=12)
        self.ax.set_xlabel('X (mm)')
        self.ax.set_ylabel('Y (mm)')
        
        self.cylinder_shadow_patch = Circle(
            self.cylinder_offset, 
            self.cylinder_shadow_radius,
            color='lightgray', 
            alpha=0.3,
            label='Cylinder Shadow',
            zorder=1
        )
        self.ax.add_patch(self.cylinder_shadow_patch)
        
        self.cylinder_patch = Circle(
            self.cylinder_offset,
            PHYSICAL_CYLINDER_RADIUS,
            color='gray',
            alpha=0.6,
            label='Cylinder (drag me)',
            picker=True,
            zorder=3
        )
        self.ax.add_patch(self.cylinder_patch)
        
        self.pillar_patch = Circle(
            self.cylinder_offset,
            CENTER_PILLAR_RADIUS,
            color='yellow',
            alpha=0.8,
            label='Light',
            zorder=4
        )
        self.ax.add_patch(self.pillar_patch)
        
        self.patch = MPLPolygon(
            self.shadow,
            closed=True,
            edgecolor='darkblue',
            facecolor='skyblue',
            alpha=0.7,
            linewidth=2,
            label='Shadow',
            zorder=2
        )
        self.ax.add_patch(self.patch)
        
        self.ax.plot(0, 0, 'k+', markersize=15, linewidth=2, label='Origin')
    
        self.ax.legend(loc='upper right')
        
        ax_slider = plt.axes([0.2, 0.1, 0.6, 0.03])
        self.slider = Slider(
            ax_slider, 
            'Virtual Cylinder\nSize (mm)', 
            20.0, 
            80.0, 
            valinit=self.virtual_cylinder_radius,
            valstep=1.0
        )
        self.slider.on_changed(self.on_slider_change)
        
        # Add Generate STL button
        ax_button = plt.axes([0.4, 0.02, 0.2, 0.05])
        self.button = Button(ax_button, 'Generate STL', color='lightgreen')
        self.button.on_clicked(self.on_generate_stl)
        
        # Connect mouse events for dragging
        self.fig.canvas.mpl_connect('pick_event', self.on_pick)
        self.fig.canvas.mpl_connect('motion_notify_event', self.on_motion)
        self.fig.canvas.mpl_connect('button_release_event', self.on_release)
        
    def on_slider_change(self, val):
        self.virtual_cylinder_radius = val
        self.update_shadow()
        
        # Update shadow patch
        self.patch.set_xy(self.shadow)
        self.fig.canvas.draw_idle()
        
    def on_pick(self, event):
        if event.artist == self.cylinder_patch:
            self.dragging = True
            # Calculate offset between mouse and cylinder center
            mouse_pos = [event.mouseevent.xdata, event.mouseevent.ydata]
            self.drag_offset = [
                self.cylinder_offset[0] - mouse_pos[0],
                self.cylinder_offset[1] - mouse_pos[1]
            ]
            
    def on_motion(self, event):
        if self.dragging and event.xdata is not None and event.ydata is not None:
            # Update cylinder position
            self.cylinder_offset = [
                event.xdata + self.drag_offset[0],
                event.ydata + self.drag_offset[1]
            ]
            
            # Update both cylinder and shadow
            self.cylinder_patch.center = self.cylinder_offset
            self.cylinder_shadow_patch.center = self.cylinder_offset
            self.pillar_patch.center = self.cylinder_offset
            
            self.fig.canvas.draw_idle()
            
    def on_release(self, event):
        self.dragging = False
        
    def on_generate_stl(self, event):
        output_file = args.image.replace('.png', '.stl')
        try:
            generate_stl(
                self.shadow,
                self.cylinder_offset[0],
                self.cylinder_offset[1],
                output_file
            )
            self.ax.set_title(
                f'STL Generated: {output_file}\n' + 
                f'Cylinder at ({self.cylinder_offset[0]:.1f}, {self.cylinder_offset[1]:.1f})',
                fontsize=12,
                color='green'
            )
            self.fig.canvas.draw_idle()
        except Exception as e:
            print(f"Error generating STL: {e}")
            self.ax.set_title(f'Error: {str(e)}', fontsize=12, color='red')
            self.fig.canvas.draw_idle()
            
    def show(self):
        """Display the interactive UI"""
        plt.show()

def main():
    designer = InteractiveShadowDesigner()
    designer.show()

if __name__ == "__main__":
    main()
