/* A cut of libdivecomputer's src/descriptor.c for the seed tests. */
static const dc_descriptor_t g_descriptors[] = {
	/* Suunto Solution */
	{"Suunto", "Solution", DC_FAMILY_SUUNTO_SOLUTION, 0, DC_TRANSPORT_SERIAL, NULL},
	{"Shearwater", "Petrel",     DC_FAMILY_SHEARWATER_PETREL, 3, DC_TRANSPORT_SERIAL | DC_TRANSPORT_BLUETOOTH, dc_filter_shearwater},
	{"Shearwater", "Perdix 2",   DC_FAMILY_SHEARWATER_PETREL, 11, DC_TRANSPORT_BLE, dc_filter_shearwater},
	{"Mares", "Puck Pro",          DC_FAMILY_MARES_ICONHD , 0x18, DC_TRANSPORT_SERIAL | DC_TRANSPORT_BLE, dc_filter_mares},
	{"Uwatec", "Aladin Tec 2G", DC_FAMILY_UWATEC_SMART, 0x12, DC_TRANSPORT_IRDA, dc_filter_uwatec},
	{"Aqualung", "i200C",   DC_FAMILY_OCEANIC_ATOM2, 0x4749, DC_TRANSPORT_SERIAL, NULL},
	{"Aqualung", "i200C",   DC_FAMILY_OCEANIC_ATOM2, 0x4859, DC_TRANSPORT_SERIAL | DC_TRANSPORT_BLE, dc_filter_oceanic},
	{"Scubapro", "G2",      DC_FAMILY_UWATEC_SMART, 0x32, DC_TRANSPORT_USBHID | DC_TRANSPORT_BLE, dc_filter_uwatec},
	{"Heinrichs Weikamp", "OSTC 2", DC_FAMILY_HW_OSTC, 0x11, DC_TRANSPORT_USB, NULL},
	{"Mares", "Puck Pro +",        DC_FAMILY_MARES_ICONHD , 0x18, DC_TRANSPORT_SERIAL | DC_TRANSPORT_BLE, dc_filter_mares},
	{"Ratio", "iX3M GPS Pro ", DC_FAMILY_DIVESYSTEM_IDIVE, 0x60, DC_TRANSPORT_SERIAL | DC_TRANSPORT_BLUETOOTH, NULL},
	{"Divesoft", "Liberty", DC_FAMILY_DIVESOFT_FREEDOM, 0x10, DC_TRANSPORT_BLE, dc_filter_divesoft},
};
