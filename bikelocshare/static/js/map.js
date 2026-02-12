document.addEventListener("DOMContentLoaded", function () {
    var groupId = "{{ group_id }}"; // Pass group ID from Flask context
    var socket = io.connect(location.protocol + '//' + document.domain + ':' + location.port);

    // Initialize the Olamap (OpenLayers map)
    var map = new ol.Map({
        target: 'map',
        layers: [
            new ol.layer.Tile({
                source: new ol.source.OSM() // OSM: OpenStreetMap layer for Olamaps (no API key needed)
            })
        ],
        view: new ol.View({
            center: ol.proj.fromLonLat([0, 0]), // Default center
            zoom: 2 // Default zoom level
        })
    });

    // Storage for markers
    var markers = {};

    // Function to update or add a marker for a user
    function updateMarker(userId, lon, lat, username) {
        // Remove the old marker if it exists
        if (markers[userId]) {
            map.removeLayer(markers[userId]);
        }

        // Create a new marker with a label
        var iconFeature = new ol.Feature({
            geometry: new ol.geom.Point(ol.proj.fromLonLat([lon, lat])),
            name: username // Store username as 'name'
        });

        var iconStyle = new ol.style.Style({
            image: new ol.style.Icon({
                anchor: [0.5, 1],
                src: 'marker.png', // Customize your marker icon here
            }),
            text: new ol.style.Text({
                text: username, // Set the label (username) below the marker
                offsetY: -25,   // Adjust the position of the text
                font: '12px Calibri,sans-serif',
                fill: new ol.style.Fill({ color: '#000' }),
                stroke: new ol.style.Stroke({
                    color: '#fff', width: 2
                })
            })
        });

        iconFeature.setStyle(iconStyle);

        var vectorSource = new ol.source.Vector({
            features: [iconFeature]
        });

        var markerLayer = new ol.layer.Vector({
            source: vectorSource
        });

        map.addLayer(markerLayer);

        // Store the marker to update it later
        markers[userId] = markerLayer;
    }

    // Request the user's location
    function requestLocation() {
        if (navigator.geolocation) {
            navigator.geolocation.watchPosition(function (position) {
                var lat = position.coords.latitude;
                var lon = position.coords.longitude;

                // Update map view to user's current location
                map.getView().setCenter(ol.proj.fromLonLat([lon, lat]));
                map.getView().setZoom(12); // Zoom closer to the user's location

                // Send the user's location to the server
                socket.emit('location_update', {
                    'group_id': groupId,
                    'user_id': '{{ session.user_id }}', // Assuming user_id is available in session
                    'latitude': lat,
                    'longitude': lon
                });

                // Update the marker on the map for the user
                updateMarker('{{ session.user_id }}', lon, lat, '{{ session.username }}');
            }, function (error) {
                console.error('Error getting location: ', error);
            });
        } else {
            alert("Geolocation is not supported by your browser.");
        }
    }

    // Call the requestLocation function to start tracking
    requestLocation();

    // Join the group room for real-time updates
    socket.emit('join_group', { 'group_id': groupId });

    // Listen for location updates and update markers on the map
    socket.on('update_map', function (data) {
        var userId = data['user_id'];
        var lon = data['longitude'];
        var lat = data['latitude'];
        var username = data['username'];  // Fetch the username from the data
    
        // Update the marker on the map for the user (with username label)
        updateMarker(userId, lon, lat, username);
    });
});
