# Shadow Lamp Designer

A Python tool for designing and generating 3D-printable shadow lamps that project custom images as shadows.

## Overview

This project converts any image into a 3D-printable cylindrical lampshade. When lit from above, the lamp casts a shadow in the shape of your chosen image. The interactive designer lets you position and scale the shadow projection before generating the final STL file.

## Features

- **Image-to-Shadow Conversion**: Extracts contours from images and projects them as shadow patterns
- **Interactive Design Tool**: Drag-and-drop interface to position the cylinder and adjust shadow size
- **3D Geometry Calculations**: Accurately computes light ray projections from a point source
- **STL Export**: Generates ready-to-print 3D models with:
  - Hollow cylindrical wall with cutout pattern
  - Bottom ring and base plate
  - Central light support pillar
  - Cross-head connector for mounting

## Requirements

Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. **Prepare an image**: Place your image file in the project directory. Works best with high-contrast silhouettes.

2. **Run the designer**:
```bash
# Use the default image (bunny.png from template folder)
python main.py

# Or specify a custom image
python main.py -i path/to/your/image.png
```

3. **Adjust the design**:
   - Use the slider to change the virtual cylinder size (affects shadow scale)
   - Drag the gray cylinder to position it relative to the shadow pattern
   - The blue shape shows the projected shadow
   - The gray circle shows the physical cylinder position

4. **Generate STL**:
   - Click "Generate STL" button
   - The STL file will be saved with the same name as your input image

## How It Works

1. The image is loaded and its contour is extracted using OpenCV
2. The contour is scaled to fit the virtual cylinder dimensions
3. A 3D projection volume is created by casting rays from the light source through the contour
4. The projection volume intersects with a hollow cylinder to create the shadow pattern
5. Support structures (base, pillar, cross-head) are added for 3D printing
6. The final mesh is exported as an STL file

## Output

The generated STL file includes:
- Base plate for stability
- Hollow cylindrical lampshade with custom cutout pattern
- Cross-head connector

## Example

### Input  

<img src="./template/bunny.png" alt="Shadow lamp example" width="500">  

### Result  

<img src="./template/bunny_reallife.jpg" alt="Shadow lamp example" width="500">


## Notes

This is just a rough implementation. There is a horizontal line visible in shadow caused by cross-head connector between cap and support pillar. Consider redesigning connection geometry to minimize shadow artifacts.
