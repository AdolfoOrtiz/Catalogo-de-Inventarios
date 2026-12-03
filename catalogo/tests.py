from django.contrib import admin
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.authtoken.models import Token
from decimal import Decimal
from catalogo.admin import ProductoAdmin
from catalogo.models import Categoria, Proveedor, Producto, MovimientoInventario


class CatalogoAPITests(APITestCase):
    def setUp(self):
        # Usuario de pruebas
        self.user = User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            first_name="Test",
            last_name="User"
        )
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + self.token.key)

        # Datos de prueba
        self.categoria = Categoria.objects.create(
            codigo="CAT-TEST",
            nombre="Electrónica de Prueba",
            descripcion="Categoría para testing"
        )
        self.proveedor = Proveedor.objects.create(
            nombre_empresa="Proveedor Test S.A.",
            rfc_o_identificacion="TES123456ABC",
            contacto_nombre="Juan Pérez",
            email="juan@provtest.com",
            telefono="5551234567"
        )
        self.producto = Producto.objects.create(
            sku="SKU-TEST-001",
            nombre="Teclado Mecánico RGB",
            descripcion="Teclado switches azules",
            precio=Decimal("1200.00"),
            costo=Decimal("800.00"),
            stock_actual=10,
            stock_minimo=3,
            categoria=self.categoria,
            proveedor=self.proveedor
        )

    # TESTS DE AUTENTICACIÓN
    def test_register_user(self):
        self.client.credentials()  # Desautenticar
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "StrongPassword123!",
            "password2": "StrongPassword123!",
            "first_name": "Nuevo",
            "last_name": "Usuario"
        }
        response = self.client.post("/api/register/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", response.data)
        self.assertIn("user_id", response.data)

    def test_custom_token_login(self):
        self.client.credentials()
        data = {
            "username": "testuser",
            "password": "testpassword123"
        }
        response = self.client.post("/api/custom-token/", data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["token"], self.token.key)

    def test_me_endpoint(self):
        response = self.client.get("/api/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "testuser")
        self.assertEqual(response.data["auth_token"], self.token.key)

    def test_logout(self):
        response = self.client.post("/api/logout/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # El token debe haber sido eliminado
        self.assertFalse(Token.objects.filter(key=self.token.key).exists())

    # TESTS DE CATEGORÍAS
    def test_list_categorias(self):
        response = self.client.get("/api/categorias/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_create_categoria(self):
        data = {
            "codigo": "CAT-NEW",
            "nombre": "Nueva Categoria",
            "descripcion": "Descripción de prueba"
        }
        response = self.client.post("/api/categorias/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["codigo"], "CAT-NEW")

    # TESTS DE PROVEEDORES
    def test_create_proveedor(self):
        data = {
            "nombre_empresa": "Distribuidor Alfa S.A.",
            "rfc_o_identificacion": "ALF990101XYZ",
            "contacto_nombre": "Carlos Méndez",
            "email": "contacto@alfa.com",
            "telefono": "4491122334"
        }
        response = self.client.post("/api/proveedores/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["rfc_o_identificacion"], "ALF990101XYZ")

    # TESTS DE PRODUCTOS (NESTED & FILTERS)
    def test_create_producto_with_nested_response(self):
        data = {
            "sku": "SKU-TEST-002",
            "nombre": "Mouse Inalámbrico",
            "descripcion": "Mouse ergonómico 2.4GHz",
            "precio": "450.00",
            "costo": "250.00",
            "stock_actual": 20,
            "stock_minimo": 5,
            "categoria": self.categoria.id,
            "proveedor": self.proveedor.id
        }
        response = self.client.post("/api/productos/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["sku"], "SKU-TEST-002")
        # Verificar serialización anidada
        self.assertNotIn("categoria", response.data)
        self.assertIn("categoria_detalle", response.data)
        self.assertNotIn("id", response.data["categoria_detalle"])
        self.assertEqual(response.data["categoria_detalle"]["codigo"], self.categoria.codigo)
        self.assertEqual(response.data["categoria_detalle"]["nombre"], self.categoria.nombre)
        self.assertNotIn("proveedor", response.data)
        self.assertIn("proveedor_detalle", response.data)
        self.assertEqual(
            response.data["proveedor_detalle"],
            {"nombre_empresa": self.proveedor.nombre_empresa},
        )

    def test_retrieve_producto_hides_categoria_id_and_shows_only_proveedor_name(self):
        response = self.client.get(f"/api/productos/{self.producto.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("categoria", response.data)
        self.assertEqual(
            response.data["categoria_detalle"],
            {
                "codigo": self.categoria.codigo,
                "nombre": self.categoria.nombre,
            },
        )
        self.assertNotIn("proveedor", response.data)
        self.assertEqual(
            response.data["proveedor_detalle"],
            {"nombre_empresa": self.proveedor.nombre_empresa},
        )

    def test_retrieve_producto_without_proveedor(self):
        producto_sin_proveedor = Producto.objects.create(
            sku="SKU-SIN-PROV",
            nombre="Cable HDMI",
            precio=Decimal("150.00"),
            costo=Decimal("70.00"),
            stock_actual=5,
            stock_minimo=2,
            categoria=self.categoria,
            proveedor=None,
        )
        response = self.client.get(f"/api/productos/{producto_sin_proveedor.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("categoria", response.data)
        self.assertNotIn("proveedor", response.data)
        self.assertIsNone(response.data["proveedor_detalle"])

    def test_filter_and_search_productos(self):
        # Crear un producto de baja existencia
        Producto.objects.create(
            sku="SKU-BAJO-01",
            nombre="Monitor Usado",
            descripcion="Monitor de exhibición",
            precio=Decimal("2500.00"),
            costo=Decimal("1500.00"),
            stock_actual=1,
            stock_minimo=3,
            categoria=self.categoria,
            proveedor=self.proveedor
        )

        # Búsqueda por texto
        response = self.client.get("/api/productos/?search=Monitor")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

        # Filtro por bajo_stock
        response_bajo = self.client.get("/api/productos/?bajo_stock=true")
        self.assertEqual(response_bajo.status_code, status.HTTP_200_OK)
        self.assertEqual(response_bajo.data["count"], 1)
        self.assertEqual(response_bajo.data["results"][0]["sku"], "SKU-BAJO-01")

        # Endpoint custom action /bajo_stock/
        response_action = self.client.get("/api/productos/bajo_stock/")
        self.assertEqual(response_action.status_code, status.HTTP_200_OK)
        self.assertEqual(response_action.data["count"], 1)

    # TESTS DE MOVIMIENTOS Y EXISTENCIAS
    def test_movimiento_entrada(self):
        data = {
            "producto": self.producto.id,
            "tipo_movimiento": "ENTRADA",
            "cantidad": 5,
            "motivo": "Compra de reabastecimiento"
        }
        response = self.client.post("/api/movimientos/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 15)  # 10 + 5
        self.assertEqual(response.data["stock_previo"], 10)
        self.assertEqual(response.data["stock_resultante"], 15)

    def test_movimiento_salida(self):
        data = {
            "producto": self.producto.id,
            "tipo_movimiento": "SALIDA",
            "cantidad": 4,
            "motivo": "Venta en mostrador #1024"
        }
        response = self.client.post("/api/movimientos/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 6)  # 10 - 4

    def test_movimiento_salida_insuficiente_falla(self):
        # Intentar sacar 20 unidades cuando solo hay 10
        data = {
            "producto": self.producto.id,
            "tipo_movimiento": "SALIDA",
            "cantidad": 20,
            "motivo": "Pedido cancelable"
        }
        response = self.client.post("/api/movimientos/", data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cantidad", response.data)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 10)  # No cambia

    def test_ajustar_stock_action(self):
        url = f"/api/productos/{self.producto.id}/ajustar_stock/"
        data = {
            "tipo_movimiento": "ENTRADA",
            "cantidad": 7,
            "motivo": "Ajuste directo de prueba"
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 17)


class ProductoAdminTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="admin_test",
            email="admin_test@example.com",
            password="AdminPassword123!"
        )
        self.categoria = Categoria.objects.create(
            codigo="CAT-ADM",
            nombre="Categoría Admin",
            descripcion="Categoría para pruebas de admin"
        )
        self.proveedor = Proveedor.objects.create(
            nombre_empresa="Proveedor Admin S.A.",
            rfc_o_identificacion="ADM123456ABC",
            contacto_nombre="Ana López",
            email="ana@provadmin.com",
            telefono="5559876543"
        )
        self.producto_agotado = Producto.objects.create(
            sku="SKU-ADM-000",
            nombre="Producto Agotado",
            precio=Decimal("100.00"),
            costo=Decimal("50.00"),
            stock_actual=0,
            stock_minimo=5,
            categoria=self.categoria,
            proveedor=self.proveedor
        )
        self.producto_bajo = Producto.objects.create(
            sku="SKU-ADM-001",
            nombre="Producto Stock Bajo",
            precio=Decimal("200.00"),
            costo=Decimal("100.00"),
            stock_actual=2,
            stock_minimo=5,
            categoria=self.categoria,
            proveedor=self.proveedor
        )
        self.producto_normal = Producto.objects.create(
            sku="SKU-ADM-002",
            nombre="Producto Normal",
            precio=Decimal("300.00"),
            costo=Decimal("150.00"),
            stock_actual=10,
            stock_minimo=5,
            categoria=self.categoria,
            proveedor=self.proveedor
        )
        self.model_admin = ProductoAdmin(Producto, admin.site)

    def test_alerta_stock_renderiza_todos_los_estados(self):
        self.assertEqual(
            self.model_admin.alerta_stock(self.producto_agotado),
            '<span style="color: red; font-weight: bold;">AGOTADO (0)</span>',
        )
        self.assertEqual(
            self.model_admin.alerta_stock(self.producto_bajo),
            '<span style="color: orange; font-weight: bold;">STOCK BAJO (2)</span>',
        )
        self.assertEqual(
            self.model_admin.alerta_stock(self.producto_normal),
            '<span style="color: green; font-weight: bold;">NORMAL (10)</span>',
        )

    def test_changelist_producto_con_stock_cero_responde_200(self):
        self.client.force_login(self.superuser)
        url = reverse("admin:catalogo_producto_changelist")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AGOTADO (0)")
        self.assertContains(response, "STOCK BAJO (2)")
        self.assertContains(response, "NORMAL (10)")
