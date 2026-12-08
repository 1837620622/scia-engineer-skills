# SAF format reference (sheets and columns)

Compiled from the official SAF documentation (saf.guide, version 2.2.0 docs,
https://github.com/StructuralAnalysisFormat/StructuralAnalysisFormat-Doc). One table per sheet:
column header, data type, required, example or allowed values.

Rules that apply to every sheet
- One sheet per object type, sheet name = object name below. Row 1 = column headers, one object per row.
- `Project` and `Model` are key/value sheets (column A key, column B value). `Model` carries
  `SAF Version`, `Global coordinate system` (Z vertical), `LCS of cross-section` (ZYX),
  `System of units` (Metric), `National code` (EC-Standard-EN ...).
- Units: coordinates and lengths in m, section dimensions and thickness in mm, forces kN, kN/m, kN/m2.
- Lists inside a cell are separated by `;` (node lists, segment and edge lists, section parameters).
- `Name` must be unique per sheet; references use names (a member's `Cross section` = a section Name).
- `Id` is optional, a GUID. Keep it stable between exports if you want SCIA's "update model" to match objects.
- SAF 2.0.0 vs 2.2.0: 2.2 added a few columns (e.g. `Boundary condition` on StructuralPointSupport).
  `scripts/saf_writer.py` writes 2.0.0 headers taken from the official 2.0.0 example file
  (`assets/saf-2.0.0-headers.json`), which every SAF-capable SCIA version reads.
- Enum text must match exactly, including case and spaces (e.g. `ULS (Ultimate Limit State)`).
  When in doubt export the same object from SCIA to SAF and copy what it writes.


## CompositeShapeDef

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | GEN_1 |
| Material name # | String | yes, if polygon is not opening | MAT_1 |
| Polygon contour # | String | -175.0; 5.0 | -75.0; 105.0 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCrossSection

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | CS1 |
| Material | String | yes | MAT1 |
| Cross-section type | Enum | yes | Parametric Manufactured Compound General |
| Shape | Enum | yes, if Cross-section type = Parametric yes, if Cross-sectio | T Section |
| Parameters [mm] | String | yes, if Cross-section type = Parametric yes, if Cross-sectio | 50; 80; 500; 450 |
| Profile | String | yes, if Cross-section type = Manufactured yes, if Cross-sect | HEB180 |
| Form code | Enum | yes, if Cross-section type = Manufactured | 1 |
| Description ID of the profile | Enum | no | 2 |
| A [m2] | Double | no | 0.075484 |
| Iy [m4] | Double | no | 0.000641 |
| Iz [m4] | Double | no | 0.013319 |
| It [m4] | Double | no | 0.0000591 |
| Iw[m6] | Double | no | 0.00015548 |
| Wply [m3] | Double | no | 0.029497 |
| Wplz [m3] | Double | no | 0.029497 |
| Id | String | no | 6bbd256e-0225-4ee5-91e5-c7ef791a33cb |

## StructuralCurveEdge

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | IE1 |
| 2D member | String | yes | S2 |
| Nodes | String | yes | N1; N2 |
| Segments | String | yes | Line; Circular Arc; Bezier; Parabolic arc; Spline |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 36606732-25e0-4fd7-ae35-bb8cb1bdcf46 |

## StructuralCurveMember

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | B1 |
| Type | String | no | General |
| Cross section | String | yes | CS1 |
| Arbitrary definition | String | no | AD1 |
| Nodes | String | yes | N2; N3; N4 |
| Segments | String | yes | Line; Circular Arc; Bezier; Parabolic arc; Spline |
| Internal nodes | String | no | N77; N78 |
| Length [m] | Double | no | 6.425 |
| Geometrical shape | Enum | no | Line Circular Arc Parabolic Arc Bezier Spline Polyline |
| LCS | Enum | yes | y by vector z by vector y by point z by point |
| LCS Rotation [deg] | Double | yes | 45.00 |
| Coordinate X [m] | Double | yes | 0.0 |
| Coordinate Y [m] | Double | yes | 0.1 |
| Coordinate Z [m] | Double | yes | 0.0 |
| System line | Enum | yes | Centre Top Bottom Left Right Top left Top right Bottom left Bottom right |
| Structural Y Eccentricity of Beg Node [mm] | Double | no | -150 |
| Structural Z Eccentricity of Beg Node [mm] | Double | no | 75 |
| Structural Y Eccentricity of End Node [mm] | Double | no | 75 |
| Structural Z Eccentricity of End Node [mm] | Double | no | 75 |
| Analysis Y Eccentricity of Beg Node [mm] | Double | yes | 75 |
| Analysis Z Eccentricity of Beg Node [mm] | Double | yes | 75 |
| Analysis Y Eccentricity of End Node [mm] | Double | yes | 75 |
| Analysis Z Eccentricity of End Node [mm] | Double | yes | 75 |
| Layer | String | no | 1st floor |
| Behaviour in analysis | Enum | yes | Standard Axial force only Compression only Tension only |
| Color | String | no | #7FFFFF00 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveMemberRib

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | B1 |
| 2D member | String | yes | S1 |
| Cross section | String | yes | CS1 |
| Nodes | String | yes | N1;N2 |
| Segments | String | yes | Line; Circular Arc |
| Internal nodes | String | no | N17; N18 |
| Length [m] | Double | no | 5.37 |
| Geometrical shape | Enum | yes | Line Circular Arc Parabolic Arc Bezier Spline Polyline |
| Alignment | Enum | yes | Bottom Centre Top |
| Eccentricity ez [mm] | Double | yes | 150 |
| Type of connection | Enum | yes | Full shear connection Partial shear connection Without Composite Action User Defined Eccentricity |
| Shape of the rib | Enum | yes | T Symmetric Right Left T Non-symmetric |
| Layer | String | no | Layer 1 |
| Behaviour in analysis | Enum | yes | Standard Axial Force Only |
| Effective width | Enum | yes | Number Of Thickness Width |
| Width left for check [mm] | Double | yes, if Shape of the rib is Right, Left or T Non-symmetric | 500 |
| Width right for check [mm] | Double | yes, if Shape of the rib is Right, Left or T Non-symmetric | 500 |
| Width left for internal forces [mm] | Double | yes, if Shape of the rib is Right, Left or T Non-symmetric | 500 |
| Width right for internal forces [mm] | Double | yes, if Shape of the rib is Right, Left or T Non-symmetric | 500 |
| Color | String | no | #808080 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveMemberVarying

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | AD1 |
| Cross sections # | String | yes | CS1,CS2 CS3 |
| Span # | Double | yes | 0.3 |
| Alignment # | Enum | yes | Centre Top Bottom Left Right Top left Top right Bottom left Bottom right |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralMaterial

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | S235 |
| Type | Enum | yes | Concrete Steel Timber Aluminium Masonry Other |
| Subtype | String | no | Hot rolled |
| Quality | String | yes | S235 |
| Unit mass [kg/m3] | Double | no | 7850 |
| E modulus [MPa] | Double | no | 210000 |
| G modulus [MPa] | Double | no | 12500 |
| Poisson Coefficient | Double | no | 0.2 |
| Thermal expansion [1/K] | Double | no | 0.000012 |
| Design properties | String | 1.1; 2 | 1 |
| Id | String | no | 6bbd256e-0225-4ee5-91e5-c7ef791a33cb |

## StructuralPointConnection

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | N1 |
| Coordinate X [m] | Double | yes | 0 |
| Coordinate Y [m] | Double | yes | 0 |
| Coordinate Z [m] | Double | yes | 0 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralProxyElement

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | Yes | SPE1 |
| Material | String | Yes | C20/25 |
| Color | String | no | #FFFF00 |
| Layer | String | no | StructuralProxyElement |
| Id | String | no | bba1ede8-4106-47fd-b5e1-48637ab87f47 |
| Structural proxy element | String | Yes | SPE1 |
| Index | Integer | Yes | 0 |
| X [m] | Double | Yes | 32.569 |
| Y [m] | Double | Yes | 12.761 |
| Z [m] | Double | Yes | 7.200 |
| Structural proxy element | String | Yes | SPE1 |
| Index | Integer | Yes | 0 |
| Definition | String | yes | (11,8,1,2,13,12,5,6) |

## StructuralStorey

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | FL1 |
| Height level [m] | Double | yes | -2.000 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceMember

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | B1 |
| Type | String | no | Plate |
| Material | String | yes | MAT_1 |
| Thickness type | Enum | yes | Constant Variable in global X Variable in global Y Variable in global Z Variable in local X Variable in local  |
| Thickness [mm] | String | yes | 200 N1:200; N2:250 |
| System plane at | Enum | yes | Bottom Centre Top |
| Nodes | String | yes | N81; N263; N659; N660 |
| Internal nodes | String | no | N22; N23 |
| Edges | String | yes | Line; Line; Circular Arc; Line or Line;Spline-5;Line;Parabolic Arc;Line |
| Area [m2] | Double | no | 2.359 |
| Layer | String | no | 1st floor |
| LCS Type | Enum | yes | x by vector y by vector Tilt of vector defined by point |
| Coordinate X [m] | Double | yes | 1 |
| Coordinate Y [m] | Double | yes | 0 |
| Coordinate Z [m] | Double | yes | 1.2 |
| LCS Rotation [deg] | Double | yes | 45.00 |
| Structural Z Eccentricity [mm] | Double | no | -125 |
| Analysis Z Eccentricity [mm] | Double | yes | -125 |
| Shape | Enum | no | Flat Curved |
| Behavior in analysis | Enum | yes | Isotropic Orthotropic Membrane Press only |
| Color | String | no | #7FFFFF00 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceMemberOpening

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | O1 |
| 2D Member | String | yes | S13 |
| Nodes | String | yes | N81; N263; N659; N660 |
| Edges | String | yes | Line; Line; Line; Line |
| Area [m2] | Double | no | 1.259 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceMemberRegion

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | R1 |
| Material | String | yes | MAT_1 |
| Thickness [mm] | Double | yes | 200 |
| System plane at | Enum | yes | Bottom Centre Top |
| 2D Member | String | yes | S13 |
| Nodes | String | yes | N81; N263; N659; N660 |
| Edges | String | yes | Line; Line; Line; Line |
| Eccentricity ez [mm] | Double | yes | -125 |
| Area [m2] | Double | no | 1.485 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## RelConnectsRigidCross

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | RC1 |
| 1D Members | String | yes value from ([StructuralCurveMember](../structural-analys | B1; B3 |
| Type | Enum | no | Fixed Hinged Custom |
| u1 | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| u2 | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| u | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| fi1 | Enum | yes | Free Rigid Flexible Non linear |
| fi2 | Enum | yes | Free Rigid Flexible Non linear |
| fi | Enum | yes | Free Rigid Flexible Non linear |
| Stiffness u1 [MN/m] | Double | yes, if u1 = Flexible, Flexible compression/tension only or  | 3.0 |
| Resitance u1 [MN] | Double | yes, if u1 = Non linear | 0.20 |
| Stiffness u2 [MN/m] | Double | yes, if u2 = Flexible, Flexible compression/tension only or  | 3.0 |
| Resitance u2 [MN] | Double | yes, if u2 = Non linear | 0.20 |
| Stiffness u [MN/m] | Double | yes, if u = Flexible, Flexible compression/tension only or N | 5.0 |
| Resitance u [MN] | Double | yes, if u = Non linear | 0.35 |
| Stiffness fi1 [MNm/rad] | Double | yes, if fi1 = Flexible or Non linear | 1.0 |
| Resistance fi1 [MNm] | Double | yes, if fi1 = Non linear | 0.05 |
| Stiffness fi2 [MNm/rad] | Double | yes, if fi2 = Flexible or Non linear | 1.0 |
| Resistance fi2 [MNm] | Double | yes, if fi2 = Non linear | 0.05 |
| Stiffness fi [MNm/rad] | Double | yes, if fi = Flexible or Non linear | 4.0 |
| Resistance fi [MNm] | Double | yes, if fi = Non linear | 0.25 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## RelConnectsRigidLink

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | RL1 |
| Nodes | String | yes | N3; N4 |
| Hinge position | Enum | yes | None Begin End Both |
| ux | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| uy | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| uz | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| fix | Enum | yes | Free Rigid Flexible Non linear |
| fiy | Enum | yes | Free Rigid Flexible Non linear |
| fiz | Enum | yes | Free Rigid Flexible Non linear |
| Stiffness X [MN/m] | Double | yes, if ux = Flexible, Flexible compression/tension only or  | 3.00 |
| Resistance X [MN] | Double | yes, if ux = Non linear | 0.25 |
| Stiffness Y [MN/m] | Double | yes, if uy = Flexible, Flexible compression/tension only or  | 2.50 |
| Resistance Y [MN] | Double | yes, if uy = Non linear | 0.30 |
| Stiffness Z [MN/m] | Double | yes, if uz = Flexible, Flexible compression/tension only or  | 2.00 |
| Resistance Z [MN] | Double | yes, if uz = Non linear | 0.75 |
| Stiffness Fix [MNm/rad] | Double | yes, if fix = Flexible or Non linear | 5.00 |
| Resistance Fix [MNm] | Double | yes, if fix = Non linear | 1.00 |
| Stiffness Fiy [MNm/rad] | Double | yes, if fiy = Flexible or Non linear | 6.25 |
| Resistance Fiy [MNm] | Double | yes, if fiy = Non linear | 0.80 |
| Stiffness Fiz [MNm/rad] | Double | yes, if fiz = Flexible or Non linear | 3.00 |
| Resistance Fiz [MNm] | Double | yes, if fiz = Non linear | 0.10 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## RelConnectsRigidMember

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | RM1 |
| Node | String | yes, if connection between node and other entity is desired  | N3 |
| 2D Members | String | yes, if connection between 2D member edge and other entity i | S1; S2 |
| Edges | String | yes, if column "2D Members" is filled otherwise no | 3; 1 |
| Internal edge | String | yes, if connection between internal edges and other entity i | IE2; IE6 |
| 1D Members | String | yes if connection between 1D member and other entity is desi | B1; B3 |
| Type | Enum | yes | Fixed Custom |
| ux | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| uy | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| uz | Enum | yes | Free Rigid Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| fix | Enum | yes | Free Rigid Flexible Non linear |
| fiy | Enum | yes | Free Rigid Flexible Non linear |
| fiz | Enum | yes | Free Rigid Flexible Non linear |
| Stiffness X [MN/m2] | Double | yes, if ux = Flexible, Flexible compression/tension or Non l | 3.00 |
| Resistance X [MN/m] | Double | yes, if ux = Non linear | 0.25 |
| Stiffness Y [MN/m2] | Double | yes, if uy = Flexible, Flexible compression/tension or Non l | 2.50 |
| Resistance Y [MN/m] | Double | yes, if uy = Non linear | 0.30 |
| Stiffness Z [MN/m2] | Double | yes, if uz = Flexible, Flexible compression/tension or Non l | 2.00 |
| Resistance Z [MN/m] | Double | yes, if uz = Non linear | 0.75 |
| Stiffness Fix [MNm/rad/m] | Double | yes, if fix = Flexible or Non linear | 5.00 |
| Resistance Fix [MNm/m] | Double | yes, if fix = Non linear | 1.00 |
| Stiffness Fiy [MNm/rad/m] | Double | yes, if fiy = Flexible or Non linear | 6.25 |
| Resistance Fiy [MNm/m] | Double | yes, if fiy = Non linear | 0.80 |
| Stiffness Fiz [MNm/rad/m] | Double | yes, if fiz = Flexible or Non linear | 3.00 |
| Resistance Fiz [MNm/m] | Double | yes, if fiz = Non linear | 0.10 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## RelConnectsStructuralMember

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | H1 |
| Member | String | yes | Beam B54 |
| Position | Enum | yes | Begin End Both |
| ux | Enum | yes | Free Rigid Flexible |
| uy | Enum | yes | Free Rigid Flexible |
| uz | Enum | yes | Free Rigid Flexible |
| fix | Enum | yes | Free Rigid Flexible |
| fiy | Enum | yes | Free Rigid Flexible |
| fiz | Enum | yes | Free Rigid Flexible |
| Stiffness X [MN/m] | Double | yes, if ux = Flexible | 100 |
| Stiffness Y [MN/m] | Double | yes, if uy = Flexible | 100 |
| Stiffness Z [MN/m] | Double | yes, if uz = Flexible | 100 |
| Stiffness Fix [MNm/rad] | Double | yes, if fix = Flexible | 50 |
| Stiffness Fiy [MNm/rad] | Double | yes, if fiy = Flexible | 50 |
| Stiffness Fiz [MNm/rad] | Double | yes, if fiz = Flexible | 50 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## RelConnectsSurfaceEdge

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | Sn6 |
| 2D Member | String | yes | S3 |
| Edge | Integer | yes | 0 |
| ux | Enum | yes | Free Rigid Flexible |
| uy | Enum | yes | Free Rigid Flexible |
| uz | Enum | yes | Free Rigid Flexible |
| fix | Enum | yes | Free Rigid Flexible |
| fiy | Enum | yes | Free Rigid Flexible |
| fiz | Enum | yes | Free Rigid Flexible |
| Stiffness X [MN/m2] | Double | yes, if ux = Flexible | 100 |
| Stiffness Y [MN/m2] | Double | yes, if uy = Flexible | 100 |
| Stiffness Z [MN/m2] | Double | yes, if uz = Flexible | 100 |
| Stiffness Fix [MNm/rad/m] | Double | yes, if fix = Flexible | 50 |
| Stiffness Fiy [MNm/rad/m] | Double | yes, if fiy = Flexible | 50 |
| Stiffness Fiz [MNm/rad/m] | Double | yes, if fiz = Flexible | 50 |
| Coordinate definition | Enum | yes | Absolute Relative |
| Origin | Enum | yes | From start From end |
| Start point [m] | Double | yes | value in meters for Coordinate definition = Absolute 0.0 value in percentage for Coordinate definition = Relat |
| End point [m] | Double | yes | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveConnection

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | Sn6 |
| Type | Enum | no | Fixed Hinged Sliding Custom |
| Member | String | yes, if on Member | B1 |
| Member Rib | String | yes, if on Rib | R1 |
| ux | Enum | yes | Free Rigid Flexible Compression only Tension only |
| uy | Enum | yes | Free Rigid Flexible Compression only Tension only |
| uz | Enum | yes | Free Rigid Flexible Compression only Tension only |
| fix | Enum | yes | Free Rigid Flexible |
| fiy | Enum | yes | Free Rigid Flexible |
| fiz | Enum | yes | Free Rigid Flexible |
| Stiffness X [MN/m2] | Double | yes, if Translation X = Flexible | 100 |
| Stiffness Y [MN/m2] | Double | yes, if Translation Y = Flexible | 100 |
| Stiffness Z [MN/m2] | Double | yes, if Translation Z = Flexible | 100 |
| Stiffness Fix [MNm/rad/m] | Double | yes, if Rx = Flexible | 50 |
| Stiffness Fiy [MNm/rad/m] | Double | yes, if Ry = Flexible | 50 |
| Stiffness Fiz [MNm/rad/m] | Double | yes, if Rz = Flexible | 50 |
| Coordinate system | Enum | yes | Global Local |
| Coordinate definition | Enum | yes | Absolute Relative |
| Origin | Enum | yes | From start From end |
| Start point [m] | Double | yes | value in meters for Coordinate definition = Absolute 0.0 value in percentage for Coordinate definition = Relat |
| End point [m] | Double | yes | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralEdgeConnection

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | Sn6 |
| Type | Enum | no | Fixed Hinged Sliding Custom |
| Boundary condition | Enum | yes | On edge On subregion edge On opening edge On internal edge |
| 2D Member | String | yes, if Boundary condition = On edge | S3 |
| 2D Member Region | String | yes, if Boundary condition action = On subregion edge | R1 |
| 2D Member Opening | String | yes, if Boundary condition action = On opening edge | O1 |
| Edge | Integer | yes, if Boundary condition = On edge, On subregion edge or O | 1 |
| Internal edge | String | yes, if Boundary condition = On internal edge | ES2 |
| ux | Enum | yes | Free Rigid Flexible Compression only Tension only |
| uy | Enum | yes | Free Rigid Flexible Compression only Tension only |
| uz | Enum | yes | Free Rigid Flexible Compression only Tension only |
| fix | Enum | yes | Free Rigid Flexible |
| fiy | Enum | yes | Free Rigid Flexible |
| fiz | Enum | yes | Free Rigid Flexible |
| Stiffness X [MN/m2] | Double | yes, if Translation X = Flexible | 100 |
| Stiffness Y [MN/m2] | Double | yes, if Translation Y = Flexible | 100 |
| Stiffness Z [MN/m2] | Double | yes, if Translation Z = Flexible | 100 |
| Stiffness Fix [MNm/rad/m] | Double | yes, if Rx = Flexible | 50 |
| Stiffness Fiy [MNm/rad/m] | Double | yes, if Ry = Flexible | 50 |
| Stiffness Fiz [MNm/rad/m] | Double | yes, if Rz = Flexible | 50 |
| Coordinate system | Enum | yes | Global Local |
| Coordinate definition | Enum | yes | Absolute Relative |
| Origin | Enum | yes | From start From end |
| Start point [m] | Double | yes | value in meters for Coordinate definition = Absolute 0.0 value in percentage for Coordinate definition = Relat |
| End point [m] | Double | yes | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralPointSupport

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | Sn6 |
| Type | Enum | no | Fixed Hinged Sliding Custom |
| Boundary condition | Enum | yes | In node On beam |
| Node | String | yes, if Boundary condition = In node | N5 |
| Member | String | yes, if Boundary condition = On beam | B1 |
| Coordinate system | Enum | yes, if Boundary condition = On beam | Global Local |
| Origin | Enum | yes, if Boundary condition = On beam | From start From end |
| Coordinate definition | Enum | yes, if Boundary condition = On beam | Absolute Relative |
| Position x [m] | Double | yes, if Boundary condition = On beam | 5.25 (absolute value [m]) 0.5 (relative value [-]) |
| ux | Enum | yes | Rigid Free Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| uy | Enum | yes | Rigid Free Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| uz | Enum | yes | Rigid Free Flexible Compression only Tension only Flexible compression only Flexible tension only Non linear |
| fix | Enum | yes | Free Rigid Flexible Non linear |
| fiy | Enum | yes | Free Rigid Flexible Non linear |
| fiz | Enum | yes | Free Rigid Flexible Non linear |
| Stiffness X [MN/m] | Double | yes, if Translation X = Flexible yes, if Translation X = Non | 100 |
| Stiffness Y [MN/m] | Double | yes, if Translation Y = Flexible yes, if Translation Y = Non | 100 |
| Stiffness Z [MN/m] | Double | yes, if Translation Z = Flexible yes, if Translation Z = Non | 100 |
| Stiffness Fix [MNm/rad] | Double | yes, if Rx = Flexible yes, if Rx = Non linear | 50 |
| Stiffness Fiy [MNm/rad] | Double | yes, if Ry = Flexible yes, if Ry = Non linear | 50 |
| Stiffness Fiz [MNm/rad] | Double | yes, if Rz = Flexible yes, if Rz = Non linear | 50 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceConnection

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | Sn6 |
| 2D Member | String | yes | S13 |
| 2D Member Region | String | no | R1 |
| Subsoil | String | yes | Gravel |
| Description | String | no | Loam/Very sandy |
| C1x [MN/m3] | Double | yes | 80.5 |
| C1y [MN/m3] | Double | yes | 35.5 |
| C1z Spring | String | no | Linear |
| C1z [MN/m3] | Double | yes | 50 |
| C2x [MN/m] | Double | yes | 15.5 |
| C2y [MN/m] | Double | yes | 10.2 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveAction

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | F3 |
| Type | String | no | Standard |
| Force action | Enum | yes | On beam On edge On subregion edge On opening edge On rib On internal edge |
| Distribution | Enum | yes | Uniform Trapez |
| Direction | Enum | yes | X Y Z Vector |
| Value 1 [kN/m] | Double | yes, if Direction = X,Y or Z | -150 |
| Value 2 [kN/m] | Double | yes, if Direction = X,Y or Z and Distribution = Trapez | -180 |
| Vector 1(X;Y;Z) [kN/m] | String | yes, if Direction = Vector | (10;10;0) |
| Vector 2(X;Y;Z) [kN/m] | String | yes, if Direction = Vector and Distribution = Trapez | (20;20;0) |
| Member | String | yes, if Force action = On beam | B11 |
| Member Rib | String | yes, if Force action = On rib | B11 |
| 2D Member | String | yes, if Force action = On edge or On internal edge | S1 |
| 2D Member Region | String | yes, if Force action = On subregion edge | R1 |
| 2D Member Opening | String | yes, if Force action = On opening edge | O1 |
| Edge | Integer | yes, if Force action = On edge, On subregion edge or On open | 1 |
| Internal edge | String | yes, if Force action = On internal edge | ES2 |
| Load case | String | yes | LC1 |
| Coordinate system | Enum | yes | Global Local |
| Location | Enum | yes | Length Projection |
| Coordinate definition | Enum | yes | Absolute Relative |
| Origin | Enum | yes | From start From end |
| Extent | Enum | yes | Full Span |
| Start point [m] | Double | yes | value in meters for Coordinate definition = Absolute 0.0 value in percentage for Coordinate definition = Relat |
| End point [m] | Double | yes | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Eccentricity ey [mm] | Double | yes | -150 |
| Eccentricity ez [mm] | Double | yes | 75 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveActionFree

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | LF5 |
| Type | String | no | Standard |
| Distribution | Enum | yes | Uniform Trapez |
| Direction | Enum | yes | X Y Z Vector |
| Value 1 [kN/m] | Double | yes, if Direction = X,Y or Z | -150 |
| Value 2 [kN/m] | Double | yes, if Direction = X,Y or Z and Distribution = Trapez | -180 |
| Vector 1(X;Y;Z) [kN/m] | String | yes, if Direction = Vector | (10;10;0) |
| Vector 2(X;Y;Z) [kN/m] | String | yes, if Direction = Vector and Distribution = Trapez | (20;20;0) |
| Load case | String | yes | LC1 |
| Coordinate X [m] | String | yes | 0.000; 2.050; 4.850; -2.000 |
| Coordinate Y [m] | String | yes | 0.500; 1.050; 2.650; -1.500 |
| Coordinate Z [m] | String | yes | 0.000; 0.000; 0.000; 0.000 |
| Segments | String | yes | Line; Circular Arc; Bezier; Parabolic arc; Spline |
| Coordinate system | Enum | yes | Global Local |
| Location | Enum | yes | Length Projection |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveActionThermal

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | LT1 |
| Force action | Enum | yes | On beam On rib |
| Variation | Enum | yes | Constant Linear |
| deltaT [°C] | Double | yes; if Variation = Constant | 5 |
| TempL [°C] | Double | yes, if Variation = Linear | 5 |
| TempR [°C] | Double | yes, if Variation = Linear | 18 |
| TempT [°C] | Double | yes, if Variation = Linear | 5 |
| TempB [°C] | Double | yes, if Variation = Linear | 5 |
| Member | String | yes, if Force action = On beam | B11 |
| Member Rib | String | yes, if Force action = On rib | B10 |
| Load case | String | yes | LC1 |
| Coordinate definition | Enum | yes | Absolute Relative |
| Origin | Enum | yes | From start From end |
| Start point [m] | Double | yes | value in meters for Coordinate definition = Absolute 0.0 value in percentage for Coordinate definition = Relat |
| End point [m] | Double | yes | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralCurveMoment

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | LMS1 |
| Type | String | no | Standard |
| Force action | Enum | yes | On beam On edge On subregion edge On opening edge On rib On internal edge |
| Distribution | Enum | yes | Uniform Trapez |
| Direction | Enum | yes | Mx My Mz |
| Value 1 [kNm/m] | Double | yes | -150 |
| Value 2 [kNm/m] | Double | yes, if Distribution = Trapez | -180 |
| Member | String | yes, if Force action = On beam | B11 |
| Member Rib | String | yes, if Force action = On rib | B11 |
| 2D Member | String | yes, if Force action = On edge or On internal edge | S1 |
| 2D Member Region | String | yes, if Force action = On subregion edge | R1 |
| 2D Member Opening | String | yes, if Force action = On opening edge | O1 |
| Edge | Integer | yes, if Force action = On edge, On opening edge or On subreg | 1 |
| Internal edge | String | yes, if Force action = On internal edge | ES2 |
| Load case | String | yes | LC1 |
| Coordinate system | Enum | yes | Global Local |
| Location | Enum | yes | Length Projection |
| Coordinate definition | Enum | yes | Absolute Relative |
| Origin | Enum | yes | From start From end |
| Extent | Enum | yes | Full Span |
| Start point [m] | Double | yes | value in meters for Coordinate definition = Absolute 0.0 value in percentage for Coordinate definition = Relat |
| End point [m] | Double | yes | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralLoadCase

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | LC1 |
| Description | String | no | Offices – Cat.B |
| Action type | Enum | yes | Permanent Variable Accidental |
| Load group | String | yes | LG 1 |
| Load type | Enum | yes | Self weight Others Prestress Dynamic Static Temperature Wind Snow Maintenance Fire Moving Seismic Standard |
| Duration | Enum | yes, if Action type = Variable | Long Medium Short Instantaneous |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralLoadCombination

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | COM1 |
| Description | String | no | variable_1 + dead load |
| Category | Enum | yes | ULS (Ultimate Limit State) SLS (Serviceability Limit State) ALS (Accidental Limit State) According national st |
| National standard | Enum | yes, If Category =According national standard | EN-ULS (STR/GEO) Set B EN-ULS (STR/GEO) Set C EN-Accidental 1 EN-Accidental 2 EN-Seismic EN-SLS Characteristic |
| Type | Enum | no, optional for Categories: ULS (Ultimate Limit State) SLS  | Envelope Linear Nonlinear |
| Load factor # | double | yes, If Category is not "According national standard" | 1.35 |
| Multiplier # | double | yes | 0.9 |
| Load case name # | String | yes | LC1 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralLoadGroup

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | LG1 |
| Load group type | Enum | yes | Permanent Variable Accidental Seismic Moving Tensioning Fire |
| Relation | Enum | yes | Exclusive Standard Together |
| Load type | String | yes, if Load group type = Variable | Domestic |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralPointAction

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | F3 |
| Type | String | no | Standard |
| Direction | Enum | yes | X Y Z Vector |
| Force action | Enum | yes | On beam In node |
| Reference node | String | yes, if Force action = In node | N3 |
| Reference member | String | yes, if Force action = On beam | B1 |
| Value [kN] | Double | yes, if Direction = X,Y or Z | -150 |
| Vector (X;Y;Z) [kN] | String | yes, if Direction = Vector | (10;10;0) |
| Load case | String | yes | LC2 |
| Coordinate system | Enum | yes | Global Local |
| Origin | Enum | yes, if Force action = On beam | From start From end |
| Coordinate definition | Enum | yes, if Force action = On beam | Absolute Relative |
| Position x [m] | Double | yes, if Force action = On beam | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Repeat (n) | Integer | yes, if Force action = On beam | 0 |
| Delta x [m] | Double | yes, if Repeat (n) > 1 | 0.3 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralPointActionFree

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | FF1 |
| Type | String | no | Standard |
| Direction | Enum | yes | X Y Z Vector |
| Value [kN] | Double | yes, if Direction = X,Y or Z | -1 |
| Vector (X;Y;Z) [kN] | String | yes, if Direction = Vector | (10;10;0) |
| Load case | String | yes | LC2 |
| Coordinate X [m] | Double | yes | -1.000 |
| Coordinate Y [m] | Double | yes | 1.000 |
| Coordinate Z [m] | Double | yes | 3.250 |
| Coordinate system | String | yes | Global |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralPointMoment

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | PF3 |
| Type | String | no | Standard |
| Direction | Enum | yes | Mx My Mz |
| Force action | Enum | yes | On beam In node |
| Reference node | String | yes if Force action = In node | N3 |
| Reference member | String | yes if Force action =On beam | B1 |
| Value [kNm] | Double | yes | -10 |
| Load case | String | yes | LC5 |
| Coordinate system | Enum | yes | Global Local |
| Origin | Enum | yes, if Force action = On beam | From start From end |
| Coordinate definition | Enum | yes, if Force action = On beam | Absolute Relative |
| Position x [m] | Double | yes, if Force action = On beam | value in meters for Coordinate definition = Absolute 5.25 value in percentage for Coordinate definition = Rela |
| Repeat (n) | Integer | yes, if Force action = On beam | 1 |
| Delta x [m] | Double | yes, if Repeat (n) > 1 | 0.3 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralPointSupportDeformation

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | RS1 |
| Point support | String | yes | Sn6 |
| Direction | Enum | yes | X Y Z Rx Ry Rz |
| Translation value [mm] | Double | yes, if Direction = X, Y, Z | -10 |
| Rotation value [mrad] | Double | yes, if Direction = Rx, Ry, Rz | -50 |
| Load case | String | yes | LC5 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceAction

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | PF3 |
| Direction | Enum | yes | X Y Z |
| Type | String | no | Standard |
| Force action | Enum | yes | On 2D member On 2D member region On 2D member distribution |
| Value [kN/m2] | Double | yes | -10 |
| 2D Member | String | yes, if Force action = On 2D member | S15 |
| 2D Member Region | String | yes, if Force action = On 2D member region | R1 |
| 2D Member Distribution | String | yes, if Force action = On 2D member distribution | FL1 |
| Load case | String | yes | LC5 |
| Coordinate system | Enum | yes | Global Local |
| Location | Enum | yes | Length Projection |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceActionDistribution

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | FL1 |
| Type | Enum | yes | Nodes Edges Beams and edges |
| Nodes | String | yes | N81; N263; N659; N660 |
| Edges | String | yes | Line; Line; Circular Arc; Line or Line;Spline-5;Line;Parabolic Arc;Line |
| Layer | String | no | Load panel |
| LCS Type | Enum | yes | x by vector y by vector Tilt of vector defined by point |
| Coordinate X [m] | Double | yes | 1 |
| Coordinate Y [m] | Double | yes | 0 |
| Coordinate Z [m] | Double | yes | 1.2 |
| LCS Rotation [deg] | Double | yes | 45.00 |
| Distribution to | Enum | yes | One way - X One way - Y Two way |
| Load applied to | String | no | B1 ; B2 ; B3 ; B5 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceActionFree

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | FF1 |
| Direction | Enum | yes | X Y Z |
| Type | String | no | Standard |
| Distribution | Enum | yes | Uniform DirectionX DirectionY DirectionXY |
| q [kN/m2] | String | yes | -10 (for "Distribution" set to "Uniform") or C1:-5; C2:-7 (for "Distribution" set to "Direction*") or C1:-3; C |
| Load case | String | yes | LC5 |
| Coordinate X [m] | Double | yes | 0.000; 2.050; 4.850; -2.000 |
| Coordinate Y [m] | Double | yes | 0.500; 1.050; 2.650; -1.500 |
| Coordinate Z [m] | Double | yes | 0.000; 0.000; 0.000; 0.000 |
| Edges | String | yes | Line; Line; Line; Line |
| Coordinate system | Enum | yes | Global Local |
| Location | Enum | yes | Length Projection |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |

## StructuralSurfaceActionThermal

| Column | Type | Required | Example / enum |
|---|---|---|---|
| Name | String | yes | LT1 |
| Variation | Enum | yes | Constant Linear |
| TempT [°C] | Double | yes | 18 |
| TempB [°C] | Double | yes, if Variation = Linear | 18 |
| 2D Member | String | yes | S15 |
| 2D Member Region | String | yes, if on region | R1 |
| Load case | String | yes | LC1 |
| Parent ID | String | no | 67b35d84-3d04-47aa-aa4a-dc1263982320 |
| Id | String | no | 39f238a5-01d0-45cf-a2eb-958170fd4f39 |


## Annex: form codes of manufactured sections (`Form code`)

| Code | Name | Description |
|---|---|---|
| 0 | - | Provisional formcode |
| 1 | I-section | Profiles symmetrical around the vertical and horizontal axes \(typically I-Sections\) |
| 2 | Rectangular Hollow Section | Rectangular Hollow Section |
| 3 | Circular Hollow Section | Circular Hollow Section |
| 4 | L-section | Equal and unequal L-sections |
| 5 | Channel Section | Profiles symmetrical around the horizontal axes Opening oriented to the right \(typically  |
| 6 | T-section | Profiles symmetrical around vertical axes Flange at the bottom \(typically T-section\) |
| 7 | Full Rectangular Section | Full Rectangular Section |
| 8 | Full Circular Section | Full Circular Section |
| 9 | T-section Up | Profiles symmetrical around vertical axes Flange at the top \(typically T-section\) |
| 10 | L-section III | Equal and unequal L-sections |
| 11 | L-section I | Equal and unequal L-sections |
| 12 | L-section IV | Equal and unequal L-sections |
| 13 | Channel Section Left | Profiles symmetrical around the horizontal axes Opening oriented to the left \(typically c |
| 14 | Asymmetric I-Section | I-sections symmetrical around vertical axis only \(typically asymmetric I-Section\) |
| 15 | Asymmetric I-Section Up | I-sections symmetrical around vertical axis only \(typically asymmetric I-Section\) |
| 16 | Z-section | Z-sections with equal or unequal flanges Top flange to the left |
| 17 | Z-section Right | Z-sections with equal or unequal flanges Top flange to the right |
| 18 | Omega Section | Omega sections Opening is oriented to the bottom |
| 19 | Omega Section Down | Omega sections Opening is oriented to the top |
| 20 | Sigma Section | Sigma sections Opening is oriented to the right Top flanges are unequal or inclined |
| 21 | Sigma Section III | Sigma sections Opening is oriented to the left Top flanges are unequal or inclined |
| 22 | Sigma Section IV | Sigma sections Opening is oriented to the left Bottom flanges are unequal or inclined |
| 23 | Sigma Section I | Sigma sections Opening is oriented to the right Bottom flanges are unequal or inclined |

## Annex: parametric shapes and parameter order (`Shape`, `Parameters [mm]`)

| Shape | Parameters in order |
|---|---|
| Circle | D |
| Rectangle | H; B |
| Double rectangle | tha; Ba; a |
| Triple rectangle | tha; Ba; a |
| Rectangle with plates | tha; Ba; thb; Bb |
| Double rectangle with plates | Ba; ha; Bb; hb |
| I Section | H; Bh; Bs; ts; th; s |
| I Section with haunch | H; B; ta; s; ts; th |
| I Section with haunch Asymmetric | H; Bt; tt; tth; Bb; tb; tbh; s |
| T Section | H; B; th; sh |
| T Section with haunch | H; Bh; Bs; Bw; th |
| C Section | A; tha1; tha2; B; thb1; thb2 |
| L Section | H; B; th; sh |
| L Section opposite | H; B; th; sh |
| U Section | H; B; th; sh |
| Oval | H; B |
| Pipe | D; t |
| Polygon | R; n |
| Trapezoid | H; Bh; Bs |
| X Section | A; tha; B; thb |
| Z Section | A; tha; B; thb1; thb2; C |
| Box | A; tha; B; thb1; thb2 |
| Double box | Ba; ha; Bb; hb |
| I rolled | H; B; t; s; R |
| I rolled asymmetric | H; s; Bt; Bb; tt; tb; R |
| Tube | H; B; s; R; r1 |
| Angle | H; B; t; R; R1 |
| Channel | H; B; t; s; R |
| T tee | H; B; t; s; R |
| Z zee | H; B; t; s; R; R1 |
| Cold formed Channel | H; B; s; r |
| Cold formed Channel with lips | H; B; s; r; c |
| Cold formed Zee | H; B; s; r |

## Annex: Description ID of the profile (profile library family, optional)

| ID | Library |
|---|---|
| 0 | not specified |
| 1 | European I beam |
| 2 | European standard beam |
| 3 | European wide flange beam |
| 4 | Wide flange column |
| 5 | Wide flange bearing pile |
| 6 | Channel with parallel flanges |
| 7 | European standard channel |
| 8 | Equal leg angle |
| 9 | Unequal leg angle |
| 10 | Leg angle |
| 11 | British universal beam |
| 12 | British universal column |
| 13 | British universal bearing pile with wide flanges |
| 14 | Wide flat bar |
| 15 | Cold formed C section |
| 16 | Cold formed angle |
| 17 | Cold formed Omega section |
| 18 | Cold formed channel section |
| 19 | Cold formed Z section |
| 20 | Circular hollow section |
| 21 | Cold formed circular hollow section |
| 22 | Flat bar |
| 23 | Structural Tee cut from I shape |
| 24 | Asymmetrical I section |
| 25 | Rectangular hollow section |
| 26 | Round bar |
| 27 | Cold formed rectangular hollow section |
| 28 | Channel section |
| 29 | British joist |
| 30 | Rail section |
| 31 | Tee shape |
| 32 | Z section |
| 33 | American wide flange beam - metric naming convention |
| 34 | American wide flange beam - imperial naming convention |
| 35 | American miscellaneous beam - metric naming convention |
| 36 | American miscellaneous beam - imperial naming convention |
| 37 | American bearing pile - metric naming convention |
| 38 | American bearing pile - imperial naming convention |
| 39 | American standard beam - metric naming convention |
| 40 | American standard beam - imperial naming convention |
| 41 | American standard channel - metric naming convention |
| 42 | American standard channel - imperial naming convention |
| 43 | American miscellaneous channel - metric naming convention |
| 44 | American miscellaneous channel - imperial naming convention |
| 45 | American single angle - metric naming convention |
| 46 | American single angle - imperial naming convention |
| 47 | American structural Tee cut from I shape - metric naming convention |
| 48 | American structural Tee cut from I shape - imperial naming convention |
| 49 | American rectangular & square hollow structural section - metric naming convention |
| 50 | American rectangular & square hollow structural section - imperial naming convention |
| 51 | American round hollow structural section - metric naming convention |
| 52 | American round hollow structural section - imperial naming convention |
| 53 | American steel pipe - metric naming convention |
| 54 | American steel pipe - imperial naming convention |
| 55 | Japanese H section |
| 56 | Cold formed ZED section |
| 57 | Cold formed Sigma section |
| 58 | Cold formed section - eave beam |
| 59 | Integrated floor beam |
| 60 | Slim floor Beam |
| 61 | Top hat beam |
| 62 | Indian Standard Light weight Channels |
| 63 | Indian Standard Column Sections |
| 64 | Indian Standard Wide flange Beams |
| 65 | Indian standard Unequal Leg angles |
| 66 | Indian Standard Medium weight Parallel flange Channels |
| 67 | Indian Standard Medium weight Channels |
| 68 | Indian Standard Medium weight Beams |
| 69 | Indian Standard Light weight Beams |
| 70 | Indian Standard Junior Channels |
| 71 | Indian Standard Junior Beams |
| 72 | Indian Standard Heavy Weight Beams |
| 73 | Indian Standard Equal Angles |
| 74 | Cold formed square and rectangular hollow section |
| 75 | Square and rectangular hollow section |
| 76 | Channel section with inclined flanges |
| 77 | T section with high web |
| 78 | T section with wide flange |
| 79 | Square bar |
| 80 | Structural Tee cut from universal beam |
| 81 | Structural Tee cut from universal column |
| 82 | Jumbo355 Square hollow section |
| 83 | Celsius355 Square hollow section |
| 84 | Hybox355 Cold formed Square hollow section |
| 85 | Jumbo355 Rectangular hollow section |
| 86 | Celsius355 Rectangular hollow section |
| 87 | Hybox355 Cold formed Rectangular hollow section |
| 88 | Jumbo355 Circular hollow section |
| 89 | Celsius355 Circular hollow section |
| 90 | Hybox355 Cold formed Circular hollow section |
| 91 | Chinese H-shape |
| 92 | Chinese Cut T-section |
| 93 | Chinese Cold formed Square pipe |
| 94 | Chinese Cold formed Rectangular tube |
| 95 | Chinese Cold formed Round pipe |
| 96 | Chinese I-beam |
| 97 | Chinese Channel steel |
| 98 | Chinese Equal leg angle steel |
| 99 | Chinese Unequal leg angle steel |
| 100 | ICEC Z Purlin |
| 101 | ICEC C Purlin |
| 102 | Brazilian I and H section |
| 103 | Celsius Large Circular hollow section |
| 104 | Cold formed Asymmetric Sigma section |
| 105 | Cold formed I-plus section |
| 106 | Cold formed IS-plus section |
| 107 | SSMA Stud - Cold formed C section with lips |
| 108 | SSMA Track - Cold formed C section without lips |
| 109 | European extra wide flange beam |
| 110 | Russian hot rolled beam |
| 111 | British parallel flange channel |
| 112 | British channel with taper flanges |
| 113 | Cold formed section METfloor |
| 114 | Cold formed channel section METframe |
| 115 | Cold formed C section METframe |
| 116 | Virtual Joist |
| 117 | Virtual Joist Girder |
| 118 | Cold formed Sigma+ section |
